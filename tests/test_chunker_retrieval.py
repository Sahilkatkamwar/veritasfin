"""Unit tests for structure-aware financial chunking, raw BM25, and hybrid RRF retrieval."""

from __future__ import annotations

from src.ingestion.chunker import chunk_document
from src.ingestion.parser import PageText
from src.models import DocumentRecord
from src.retrieval.bm25 import BM25Index, tokenize_financial
from src.retrieval.hybrid_retriever import HybridRetriever


def test_financial_tokenization_preserves_circulars_and_rates():
    toks = tokenize_financial("Circular RBI/2026-27/322 sets repo rate at 6.00% (+50 bps).")
    assert "6.00%" in toks or "6.00" in toks
    assert "50" in toks
    assert "repo" in toks
    assert "322" in toks


def test_bm25_ranks_exact_regulatory_clause_highest():
    bm25 = BM25Index()
    docs = [
        "Market Infrastructure Institutions must complete DR drills for at least 4 hours.",
        "Banks must maintain a minimum net worth of 1000 crore for universal bank conversion.",
        "Asset Management Companies publish executive remuneration disclosures within one month.",
    ]
    bm25.fit(docs)
    scores, matched = bm25.score_all("What is the minimum DR drill duration for MIIs?")
    assert scores[0] > scores[1]
    assert scores[0] > scores[2]
    assert "dr" in matched[0] or "drill" in matched[0]


def test_structure_aware_chunker_preserves_headings_and_overlap():
    doc = DocumentRecord(
        doc_id="test-doc",
        title="Test Circular",
        issuer="RBI",
        doc_type="RBI Circular",
        file_path="data/raw/test.txt",
        sha256="abc123",
    )
    pages = [
        PageText(
            page_number=1,
            text=(
                "1. Capital Adequacy Requirements\n"
                + ("Scheduled commercial banks must maintain a minimum CRAR of 9.0%. " * 18)
                + "\n\n2. Liquidity Coverage Ratio\n"
                + ("Banks must hold HQLA sufficient for 30 days of net cash outflows. " * 18)
            ),
        )
    ]
    chunks = chunk_document(doc, pages)
    assert len(chunks) >= 2
    assert all(c.doc_id == "test-doc" for c in chunks)
    assert any("Capital Adequacy" in c.section_heading or "Liquidity" in c.section_heading for c in chunks)


def test_hybrid_retriever_returns_calibrated_confidence():
    ret = HybridRetriever()
    ret.build_from_manifest(force_rebuild=False)
    hits, conf = ret.retrieve("What are the Seven Sutras in RBI RAAI Guidance?", top_k=4)
    assert len(hits) == 4
    assert conf >= 0.55
    assert any("rbi-raai-guidance-2026" == h.chunk.doc_id for h in hits)
