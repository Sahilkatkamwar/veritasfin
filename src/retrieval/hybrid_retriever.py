"""Hybrid Dense + BM25 Retriever with Reciprocal Rank Fusion (RRF) & confidence scoring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
import numpy as np

from src.config import settings
from src.ingestion.chunker import chunk_document
from src.ingestion.parser import extract_pages
from src.models import ChunkRecord, DocumentRecord, RetrievedChunk
from src.retrieval.bm25 import BM25Index
from src.retrieval.embedder import DenseEmbedder
from src.retrieval.vector_store import LocalVectorStore


class HybridRetriever:
    """Combines dense semantic similarity and Okapi BM25 via Reciprocal Rank Fusion."""

    def __init__(self, store: Optional[LocalVectorStore] = None) -> None:
        self.store = store or LocalVectorStore(settings.db_path)
        self.embedder_path = settings.data_dir / "embedder.pkl"
        self.embedder = DenseEmbedder(n_components=256)
        self.bm25 = BM25Index()
        self.documents: list[DocumentRecord] = []
        self.chunks: list[ChunkRecord] = []
        self.embeddings: np.ndarray = np.zeros((0, 256), dtype=np.float32)

    def build_from_manifest(self, force_rebuild: bool = False) -> None:
        """Load indexed chunks from SQLite or ingest all documents from corpus_manifest.json."""
        if not force_rebuild and self.embedder_path.exists():
            docs = self.store.load_documents()
            chunks, embs = self.store.load_chunks_and_embeddings()
            if docs and chunks:
                self.documents = docs
                self.chunks = chunks
                self.embeddings = embs
                self.embedder = DenseEmbedder.load(self.embedder_path)
                self.bm25.fit([f"{c.doc_title} {c.section_heading} {c.content}" for c in self.chunks])
                return

        if not settings.manifest_path.exists():
            raise FileNotFoundError(
                f"Manifest not found at {settings.manifest_path}. Run scripts/fetch_corpus.py first."
            )

        manifest = json.loads(settings.manifest_path.read_text(encoding="utf-8"))
        self.store.clear()
        all_docs: list[DocumentRecord] = []
        doc_chunks_map: list[tuple[DocumentRecord, list[ChunkRecord]]] = []

        for entry in manifest:
            file_path = settings.root_dir / entry["file_path"]
            if not file_path.exists():
                continue
            pages = extract_pages(file_path)
            doc = DocumentRecord(
                doc_id=entry["doc_id"],
                title=entry["title"],
                issuer=entry["issuer"],
                doc_type=entry["doc_type"],
                circular_number=entry.get("circular_number"),
                published_date=entry.get("published_date"),
                source_url=entry.get("source_url"),
                file_path=entry["file_path"],
                sha256=entry["sha256"],
                page_count=len(pages) or entry.get("page_count", 1),
                chunk_count=0,
            )
            chunks = chunk_document(doc, pages)
            doc.chunk_count = len(chunks)
            all_docs.append(doc)
            doc_chunks_map.append((doc, chunks))

        flat_chunks = [c for _, cs in doc_chunks_map for c in cs]
        corpus_texts = [f"{c.doc_title} {c.section_heading} {c.content}" for c in flat_chunks]
        embs = self.embedder.fit_transform(corpus_texts)
        self.embedder.save(self.embedder_path)

        offset = 0
        for doc, cs in doc_chunks_map:
            n = len(cs)
            self.store.upsert_document_and_chunks(doc, cs, embs[offset : offset + n])
            offset += n

        self.documents = all_docs
        self.chunks = flat_chunks
        self.embeddings = embs
        self.bm25.fit(corpus_texts)

    def ingest_uploaded_file(
        self,
        doc_id: str,
        title: str,
        issuer: str,
        doc_type: str,
        file_path: Path,
        sha256: str,
        circular_number: Optional[str] = None,
    ) -> DocumentRecord:
        """Parse, chunk, and index a newly uploaded document live into the corpus."""
        pages = extract_pages(file_path)
        doc = DocumentRecord(
            doc_id=doc_id,
            title=title,
            issuer=issuer,
            doc_type=doc_type,
            circular_number=circular_number,
            published_date="2026-12-16",
            source_url=None,
            file_path=str(file_path.relative_to(settings.root_dir)).replace("\\", "/"),
            sha256=sha256,
            page_count=len(pages) or 1,
            chunk_count=0,
        )
        new_chunks = chunk_document(doc, pages)
        doc.chunk_count = len(new_chunks)

        # Refit dense + BM25 across updated corpus so vocabulary includes new doc terms
        existing = [c for c in self.chunks if c.doc_id != doc_id]
        combined_chunks = existing + new_chunks
        corpus_texts = [f"{c.doc_title} {c.section_heading} {c.content}" for c in combined_chunks]
        embs = self.embedder.fit_transform(corpus_texts)
        self.embedder.save(self.embedder_path)

        # Persist all docs with updated embeddings
        self.documents = [d for d in self.documents if d.doc_id != doc_id] + [doc]
        doc_to_chunks: dict[str, list[tuple[int, ChunkRecord]]] = {}
        for idx, c in enumerate(combined_chunks):
            doc_to_chunks.setdefault(c.doc_id, []).append((idx, c))

        for d in self.documents:
            items = doc_to_chunks.get(d.doc_id, [])
            indices = [i for i, _ in items]
            cs = [c for _, c in items]
            if cs:
                self.store.upsert_document_and_chunks(d, cs, embs[indices])

        self.chunks = combined_chunks
        self.embeddings = embs
        self.bm25.fit(corpus_texts)
        return doc

    def retrieve(
        self,
        query: str,
        top_k: int = 6,
        doc_type_filter: Optional[str] = None,
    ) -> tuple[list[RetrievedChunk], float]:
        """Execute hybrid Dense + BM25 retrieval with RRF and return (results, confidence_0_to_1)."""
        if not self.chunks:
            return [], 0.0

        q_vec = self.embedder.transform([query])[0]
        dense_scores = (self.embeddings @ q_vec).tolist()
        bm25_raw, matched_terms_all = self.bm25.score_all(query)

        max_bm25 = max(bm25_raw) if bm25_raw else 1.0
        bm25_norm = [s / max_bm25 if max_bm25 > 0 else 0.0 for s in bm25_raw]

        # Candidate indices optionally filtered by doc_type
        valid_indices = [
            i
            for i, c in enumerate(self.chunks)
            if not doc_type_filter or doc_type_filter == "ALL" or c.doc_type == doc_type_filter
        ]
        if not valid_indices:
            return [], 0.0

        dense_ranked = sorted(valid_indices, key=lambda i: dense_scores[i], reverse=True)
        bm25_ranked = sorted(valid_indices, key=lambda i: bm25_raw[i], reverse=True)

        dense_rank_map = {idx: rank + 1 for rank, idx in enumerate(dense_ranked)}
        bm25_rank_map = {idx: rank + 1 for rank, idx in enumerate(bm25_ranked)}

        rrf_scores: dict[int, float] = {}
        k = settings.rrf_k
        for idx in valid_indices:
            rrf_d = settings.dense_weight / (k + dense_rank_map[idx])
            rrf_b = settings.bm25_weight / (k + bm25_rank_map[idx])
            # Small bonus for matched terms coverage
            term_bonus = 0.002 * len(matched_terms_all[idx])
            rrf_scores[idx] = rrf_d + rrf_b + term_bonus

        top_indices = sorted(valid_indices, key=lambda i: rrf_scores[i], reverse=True)[:top_k]

        results: list[RetrievedChunk] = []
        for idx in top_indices:
            results.append(
                RetrievedChunk(
                    chunk=self.chunks[idx],
                    rrf_score=round(rrf_scores[idx], 5),
                    dense_score=round(max(0.0, dense_scores[idx]), 4),
                    bm25_score=round(bm25_norm[idx], 4),
                    matched_terms=matched_terms_all[idx],
                )
            )

        # Calibrated retrieval confidence combining dense cosine, BM25 match quality, and query-entity coverage
        if results:
            top_dense = max(r.dense_score for r in results[:2])
            top_raw_bm25 = max(bm25_raw[i] for i in top_indices[:2])
            max_matched = max(len(r.matched_terms) for r in results[:3])
            from src.retrieval.bm25 import tokenize_financial

            q_tok_count = max(1, len(set(tokenize_financial(query))))
            term_cov = min(1.0, max_matched / q_tok_count)
            entity_cov, _ = self.compute_query_entity_coverage(query, results[:3])
            bm25_strength = min(1.0, top_raw_bm25 / 12.0)
            raw_conf = 0.40 * top_dense + 0.30 * bm25_strength + 0.30 * term_cov
            # Penalize confidence sharply if distinctive entities/terms in the query are missing
            confidence = min(1.0, raw_conf * (0.20 + 0.80 * entity_cov))
        else:
            confidence = 0.0

        return results, round(confidence, 4)

    @staticmethod
    def compute_query_entity_coverage(query: str, chunks: list[RetrievedChunk]) -> tuple[float, list[str]]:
        """Measure what fraction of distinctive query entities/terms appear in retrieved chunks."""
        import re
        from src.retrieval.bm25 import tokenize_financial

        if not chunks:
            return 0.0, []

        combined_text = " ".join(
            f"{rc.chunk.doc_title} {rc.chunk.section_heading} {rc.chunk.content}" for rc in chunks
        ).lower()

        # Generic question/filler words that shouldn't penalize coverage
        generic_q = {
            "what", "which", "when", "where", "how", "why", "who", "does", "did", "mentioned",
            "explain", "describe", "list", "state", "tell", "give", "provide", "under", "minimum",
            "maximum", "required", "require", "requirements", "core", "main", "key", "guidelines",
            "circular", "direction", "directions", "report", "annual", "policy", "framework",
            "disclosures", "disclosure", "norms", "rule", "rules", "sector", "financial", "banks",
            "bank", "entities", "entity", "year", "percent", "percentage", "rate", "rates", "total",
            "value", "limit", "limits", "timeline", "timelines", "ratio", "criteria", "eligibility",
            "regarding", "definition", "defined", "mean", "meaning", "four", "three", "two", "one",
        }
        q_tokens = [t for t in dict.fromkeys(tokenize_financial(query)) if t not in generic_q]
        if not q_tokens:
            return 1.0, []

        # Also detect non-sentence-initial capitalized proper nouns (e.g. Tesla, Cybertruck, HDFC, Apple)
        words = re.findall(r"\b[A-Za-z][A-Za-z0-9-]{2,}\b", query)
        proper_nouns = {
            w.lower()
            for i, w in enumerate(words)
            if i > 0 and w[0].isupper() and w.lower() not in generic_q
        }

        missing: list[str] = []
        hits = 0
        for tok in q_tokens:
            if tok in combined_text:
                hits += 1
            else:
                missing.append(tok)

        cov = hits / len(q_tokens)
        # If explicit proper nouns (e.g., Tesla, Cybertruck) are completely missing, penalize heavily
        missing_proper = [p for p in proper_nouns if p not in combined_text]
        if missing_proper:
            cov *= max(0.15, 1.0 - 0.45 * len(missing_proper))

        return round(min(1.0, cov), 4), missing
