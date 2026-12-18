"""Agent tools: primary hybrid search, secondary regulatory feed fallback, and calculation check."""

from __future__ import annotations

import json
import re
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import settings
from src.models import ChunkRecord, RetrievedChunk
from src.retrieval.bm25 import tokenize_financial
from src.retrieval.hybrid_retriever import HybridRetriever


def tool_primary_corpus_search(
    retriever: HybridRetriever,
    query: str,
    top_k: int,
    doc_type_filter: str | None = None,
) -> tuple[list[RetrievedChunk], float]:
    """Tool 1: Search the indexed 15-document primary RBI/SEBI/Annual Report corpus."""
    return retriever.retrieve(query=query, top_k=top_k, doc_type_filter=doc_type_filter)


def tool_secondary_regulatory_lookup(query: str, top_k: int = 2) -> list[RetrievedChunk]:
    """Tool 2 (Fallback): Query secondary external regulatory reference feed when primary confidence is low."""
    if not settings.secondary_feed_path.exists():
        return []

    records = json.loads(settings.secondary_feed_path.read_text(encoding="utf-8"))
    if not records:
        return []

    q_toks = set(tokenize_financial(query))
    corpus_texts = [f"{r['title']} {r['content']}" for r in records]
    try:
        mat = TfidfVectorizer(ngram_range=(1, 2)).fit_transform([query] + corpus_texts)
        sims = (mat[0] @ mat[1:].T).toarray()[0]
    except ValueError:
        sims = [0.0] * len(records)

    scored: list[tuple[float, dict, list[str]]] = []
    for idx, rec in enumerate(records):
        r_toks = set(tokenize_financial(corpus_texts[idx]))
        matched = sorted(q_toks & r_toks)
        overlap = len(matched) / max(1, len(q_toks))
        score = 0.55 * float(sims[idx]) + 0.45 * overlap
        if score >= 0.16 and len(matched) >= 2:
            scored.append((score, rec, matched))

    scored.sort(key=lambda x: x[0], reverse=True)
    results: list[RetrievedChunk] = []
    for rank, (score, rec, matched) in enumerate(scored[:top_k]):
        chunk = ChunkRecord(
            chunk_id=f"sec::{rec['ref_id']}",
            doc_id=rec["ref_id"],
            doc_title=f"[Secondary Source] {rec['title']}",
            issuer=rec["source"],
            doc_type="Secondary Regulatory Feed",
            circular_number=rec["ref_id"],
            chunk_index=rank,
            page_number=1,
            section_heading=rec["source"],
            content=rec["content"],
            token_count=len(rec["content"].split()),
            is_secondary_source=True,
            source_url=rec.get("url"),
        )
        results.append(
            RetrievedChunk(
                chunk=chunk,
                rrf_score=round(score, 4),
                dense_score=round(score, 4),
                bm25_score=round(score, 4),
                matched_terms=matched,
            )
        )
    return results


def tool_quantitative_context_check(query: str, chunks: list[RetrievedChunk]) -> str:
    """Tool 3: Inspect retrieved passages for key financial numbers/rates relevant to the query."""
    nums_found: list[str] = []
    pattern = re.compile(r"(?:rs\.?|inr)?\s*\d+(?:,\d{2,3})*(?:\.\d+)?\s*(?:%|bps|crore|lakh|hours|minutes|days|months|years)", re.I)
    for rc in chunks[:3]:
        for m in pattern.findall(rc.chunk.content):
            val = re.sub(r"\s+", " ", m.strip())
            if val not in nums_found:
                nums_found.append(val)
            if len(nums_found) >= 6:
                break
        if len(nums_found) >= 6:
            break

    if not nums_found:
        return "No quantitative financial thresholds extracted in top-3 passages."
    return f"Extracted quantitative anchors for verification: {', '.join(nums_found)}."
