"""Calibrated Trust & Hallucination Risk Scorer for regulated financial RAG."""

from __future__ import annotations

from src.config import settings
from src.models import ClaimVerification, CrossSourceConflict, TrustBreakdown


def compute_trust_breakdown(
    claims: list[ClaimVerification],
    retrieval_confidence: float,
    strict_trust_mode: bool = True,
    query_entity_coverage: float = 1.0,
    missing_entities: list[str] | None = None,
    conflicts: list[CrossSourceConflict] | None = None,
) -> TrustBreakdown:
    """Compute transparent, calibrated Trust Score (0-100) and abstention decision."""
    ret_pct = round(min(100.0, max(0.0, retrieval_confidence * 100.0)), 1)
    missing_entities = missing_entities or []
    conflicts = conflicts or []

    if not claims:
        return TrustBreakdown(
            trust_score=0.0,
            hallucination_risk="ABSTAINED" if strict_trust_mode else "HIGH",
            faithfulness_score=0.0,
            citation_coverage=0.0,
            numeric_fidelity=0.0,
            retrieval_confidence=ret_pct,
            supported_count=0,
            partial_count=0,
            unsupported_count=0,
            abstained=strict_trust_mode,
            abstain_reason="Insufficient verifiable claims or evidence retrieved for this query." if strict_trust_mode else None,
        )

    supported = sum(1 for c in claims if c.verdict == "SUPPORTED")
    partial = sum(1 for c in claims if c.verdict == "PARTIALLY_SUPPORTED")
    unsupported = sum(1 for c in claims if c.verdict == "UNSUPPORTED")
    total = len(claims)

    # Faithfulness: weighted entailment + verdict weight
    verdict_weights = {"SUPPORTED": 1.0, "PARTIALLY_SUPPORTED": 0.55, "UNSUPPORTED": 0.0}
    faithfulness = 100.0 * sum(
        0.55 * verdict_weights[c.verdict] + 0.45 * c.confidence for c in claims
    ) / total

    # Citation coverage: full credit for SUPPORTED, half for PARTIAL
    citation_cov = 100.0 * (supported + 0.5 * partial) / total

    # Numeric fidelity: mean numeric fidelity across all claims
    numeric_fid = 100.0 * sum(c.numeric_fidelity for c in claims) / total

    # Cross-source & temporal consistency
    conflict_penalty_pts = sum(28.0 if cf.severity == "HIGH" else 18.0 for cf in conflicts)
    cross_source_consistency = round(max(25.0, 100.0 - conflict_penalty_pts), 1)

    # Raw composite trust score
    raw_trust = (
        0.40 * faithfulness
        + 0.22 * citation_cov
        + 0.18 * numeric_fid
        + 0.10 * ret_pct
        + 0.10 * cross_source_consistency
    )

    # Hallucination & conflict penalty
    penalty = 18.0 * (unsupported / total) + (6.0 if unsupported > 0 else 0.0)
    if conflicts:
        penalty += min(18.0, 7.0 * len(conflicts))
    # Query-entity grounding penalty if key queried entities are missing from retrieved docs
    if query_entity_coverage < 0.55:
        penalty += (0.55 - query_entity_coverage) * 85.0
    trust_score = round(max(0.0, min(100.0, raw_trust - penalty)), 1)

    entity_gap = query_entity_coverage < 0.40
    should_abstain = strict_trust_mode and (
        retrieval_confidence < 0.18
        or entity_gap
        or trust_score < settings.abstain_trust_threshold
        or (unsupported > supported and unsupported >= 1)
    )

    if should_abstain:
        risk = "ABSTAINED"
        if entity_gap and missing_entities:
            abstain_reason = (
                f"Entity Grounding Gate triggered: key queried terms/entities ({', '.join(missing_entities[:5])}) "
                f"were not found in the indexed financial corpus or secondary feed (coverage {query_entity_coverage * 100:.0f}%)."
            )
        else:
            abstain_reason = (
                f"Trust Gate triggered (Trust Score {trust_score:.1f}% < {settings.abstain_trust_threshold:.0f}% "
                f"or retrieval confidence {ret_pct:.1f}% too low, with {unsupported} unverified claim(s)). "
                "System abstained rather than returning an ungrounded financial statement."
            )
    elif unsupported == 0 and not conflicts and trust_score >= 78.0:
        risk = "LOW"
        abstain_reason = None
    elif unsupported <= 1 and trust_score >= 55.0:
        risk = "MEDIUM"
        abstain_reason = None
    else:
        risk = "HIGH"
        abstain_reason = None

    return TrustBreakdown(
        trust_score=trust_score,
        hallucination_risk=risk,
        faithfulness_score=round(faithfulness, 1),
        citation_coverage=round(citation_cov, 1),
        numeric_fidelity=round(numeric_fid, 1),
        retrieval_confidence=ret_pct,
        cross_source_consistency=cross_source_consistency,
        supported_count=supported,
        partial_count=partial,
        unsupported_count=unsupported,
        conflicts=conflicts,
        abstained=should_abstain,
        abstain_reason=abstain_reason,
    )
