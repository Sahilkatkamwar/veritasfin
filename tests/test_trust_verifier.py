"""Unit tests for claim verification, numeric mismatch detection, and strict abstention."""

from __future__ import annotations

from src.models import ChunkRecord, RetrievedChunk
from src.trust.claim_verifier import verify_claims
from src.trust.consistency_checker import detect_cross_source_conflicts
from src.trust.trust_scorer import compute_trust_breakdown


def _mock_chunk(content: str, chunk_id: str = "doc::c0001") -> RetrievedChunk:
    return RetrievedChunk(
        chunk=ChunkRecord(
            chunk_id=chunk_id,
            doc_id="doc",
            doc_title="RBI LAF Circular",
            issuer="RBI",
            doc_type="RBI Circular",
            chunk_index=1,
            page_number=1,
            section_heading="Monetary Policy",
            content=content,
            token_count=len(content.split()),
        ),
        rrf_score=0.05,
        dense_score=0.82,
        bm25_score=0.90,
        matched_terms=["repo", "rate"],
    )


def test_supported_claim_with_exact_numbers_is_verified():
    ev = [_mock_chunk("The Monetary Policy Committee increased the policy repo rate by 50 basis points from 5.50 per cent to 6.00 per cent.")]
    claims = verify_claims(
        "The Monetary Policy Committee increased the policy repo rate by 50 basis points from 5.50 per cent to 6.00 per cent [C1].",
        ev,
    )
    assert len(claims) == 1
    assert claims[0].verdict == "SUPPORTED"
    assert claims[0].numeric_fidelity == 1.0


def test_fabricated_number_is_flagged_as_unsupported():
    ev = [_mock_chunk("The Monetary Policy Committee increased the policy repo rate by 50 basis points from 5.50 per cent to 6.00 per cent.")]
    claims = verify_claims(
        "The Monetary Policy Committee increased the policy repo rate by 125 basis points to 7.75 per cent [C1].",
        ev,
    )
    assert len(claims) == 1
    assert claims[0].verdict == "UNSUPPORTED"
    assert claims[0].numeric_fidelity < 0.5
    assert any("UNVERIFIED_NUMBERS" in issue for issue in claims[0].flagged_issues)


def test_strict_trust_scorer_abstains_on_low_entity_coverage():
    ev = [_mock_chunk("Real GDP growth for 2025-26 was projected at 6.5 per cent.")]
    claims = verify_claims("Real GDP growth for 2025-26 was projected at 6.5 per cent [C1].", ev)
    trust = compute_trust_breakdown(
        claims=claims,
        retrieval_confidence=0.12,
        strict_trust_mode=True,
        query_entity_coverage=0.10,
        missing_entities=["tesla", "cybertruck"],
    )
    assert trust.abstained is True
    assert trust.hallucination_risk == "ABSTAINED"


def test_cross_source_temporal_conflict_flags_contradictory_repo_rates():
    c1 = RetrievedChunk(
        chunk=ChunkRecord(
            chunk_id="rbi-ar::c0001",
            doc_id="rbi-ar-monetary-policy-2026",
            doc_title="RBI Annual Report 2025-26 – Monetary Policy Operations",
            issuer="RBI",
            doc_type="Annual Report",
            published_date="2026-05-29",
            chunk_index=1,
            page_number=1,
            section_heading="Monetary Policy",
            content="The MPC reduced the policy repo rate by a cumulative 100 basis points (bps) to 5.25 per cent during 2025-26.",
            token_count=20,
        ),
        rrf_score=0.05,
        dense_score=0.80,
        bm25_score=0.85,
        matched_terms=["repo", "rate"],
    )
    c2 = RetrievedChunk(
        chunk=ChunkRecord(
            chunk_id="rbi-laf::c0000",
            doc_id="rbi-laf-rates-2026",
            doc_title="RBI LAF Change in Rates Circular",
            issuer="RBI",
            doc_type="RBI Circular",
            published_date="2026-12-04",
            chunk_index=0,
            page_number=1,
            section_heading="LAF Rates",
            content="As announced on December 04, 2026, MPC decided to increase the policy repo rate by 50 basis points from 5.50 per cent to 6.00 per cent.",
            token_count=24,
        ),
        rrf_score=0.05,
        dense_score=0.80,
        bm25_score=0.85,
        matched_terms=["repo", "rate"],
    )
    answer = (
        "The MPC reduced the policy repo rate by a cumulative 100 basis points (bps) to 5.25 per cent during 2025-26 [C1]. "
        "As announced on December 04, 2026, MPC decided to increase the policy repo rate by 50 basis points from 5.50 per cent to 6.00 per cent [C2]."
    )
    claims = verify_claims(answer, [c1, c2])
    conflicts = detect_cross_source_conflicts(claims, [c1, c2])
    assert len(conflicts) >= 2
    assert any(cf.metric == "Policy Repo Rate" and cf.conflict_type == "TEMPORAL_SHIFT" for cf in conflicts)
    assert any(cf.metric == "Policy Repo Rate Action (bps)" for cf in conflicts)

    trust = compute_trust_breakdown(
        claims=claims,
        retrieval_confidence=0.85,
        strict_trust_mode=True,
        conflicts=conflicts,
    )
    assert trust.hallucination_risk == "MEDIUM"
    assert trust.cross_source_consistency < 100.0
    assert trust.trust_score < 85.0
