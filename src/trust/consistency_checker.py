"""Cross-citation consistency and temporal reconciliation checker for financial RAG."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Optional

from src.models import ClaimVerification, CrossSourceConflict, RetrievedChunk

PERIOD_RE = re.compile(
    r"\b(?:"
    r"(?:FY\s*)?20\d{2}-\d{2}"
    r"|(?:since|as\s+on|dated|effective|during)\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+20\d{2}"
    r"|(?:since|in)\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}"
    r"|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+20\d{2}"
    r"|Q[1-4]:?20\d{2}-\d{2}"
    r")\b",
    re.I,
)

FROM_TO_PCT_RE = re.compile(
    r"from\s+(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)\s+to\s+(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)",
    re.I,
)
TO_PCT_RE = re.compile(
    r"(?:to|at|of|stood\s+at|projected\s+at|adjusted\s+to)\s+(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)",
    re.I,
)
ANY_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)", re.I)
BPS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:bps|basis\s+points?)", re.I)

CUT_WORDS = {"reduce", "reduced", "reduction", "cut", "cuts", "easing", "lowered", "eased", "decrease", "decreased"}
HIKE_WORDS = {"increase", "increased", "hike", "hiked", "raise", "raised", "tightening", "tightened"}


@dataclass
class _MetricObs:
    metric: str
    normalized_value: str
    display_value: str
    direction: str  # "cut" | "hike" | "neutral"
    claim_id: str
    chunk_id: Optional[str]
    doc_id: Optional[str]
    doc_title: str
    published_date: Optional[str]
    period_label: str


def _extract_period_label(text: str, published_date: Optional[str]) -> str:
    matches = [re.sub(r"\s+", " ", m.strip()) for m in PERIOD_RE.findall(text)]
    if matches:
        # Prefer explicit inline period; pair with doc date if available
        inline = ", ".join(dict.fromkeys(matches[:2]))
        return f"{inline} (doc {published_date})" if published_date else inline
    return f"doc {published_date}" if published_date else "unspecified period"


def _extract_pct_for_anchor(text: str, anchor_pattern: re.Pattern[str]) -> Optional[str]:
    m = anchor_pattern.search(text)
    if not m:
        return None
    # Look in a tight window after/around the anchor match so unrelated percentages in the sentence don't leak
    start = max(0, m.start() - 25)
    end = min(len(text), m.end() + 95)
    window = text[start:end]

    ft = FROM_TO_PCT_RE.search(window)
    if ft:
        return ft.group(2)
    tp = TO_PCT_RE.search(window)
    if tp:
        return tp.group(1)
    ap = ANY_PCT_RE.search(window)
    if ap:
        return ap.group(1)
    return None


def _extract_observations(
    claim: ClaimVerification,
    chunk_map: dict[str, RetrievedChunk],
) -> list[_MetricObs]:
    text = claim.claim_text
    low = text.lower()
    rc = chunk_map.get(claim.cited_chunk_id or "")
    doc_id = rc.chunk.doc_id if rc else None
    doc_title = (rc.chunk.doc_title if rc else claim.cited_doc_title) or "Unknown Source"
    pub_date = rc.chunk.published_date if rc else None
    period = _extract_period_label(text, pub_date)

    obs: list[_MetricObs] = []

    # 1. Policy Repo Rate (%)
    if "repo rate" in low:
        val = _extract_pct_for_anchor(text, re.compile(r"(?:policy\s+)?repo\s+rate", re.I))
        if val:
            norm = f"{float(val):.2f}%"
            obs.append(
                _MetricObs(
                    metric="Policy Repo Rate",
                    normalized_value=norm,
                    display_value=norm,
                    direction="neutral",
                    claim_id=claim.claim_id,
                    chunk_id=claim.cited_chunk_id,
                    doc_id=doc_id,
                    doc_title=doc_title,
                    published_date=pub_date,
                    period_label=period,
                )
            )

    # 2. Policy Repo Rate Change (bps) — only capture explicit policy rate moves (cut/hike), not WACR spreads
    if "repo" in low and BPS_RE.search(text):
        for bps_m in BPS_RE.finditer(text):
            win = text[max(0, bps_m.start() - 60) : min(len(text), bps_m.end() + 45)].lower()
            if "repo" not in win:
                continue
            toks = set(re.findall(r"[a-z]+", win))
            if toks & HIKE_WORDS:
                direction = "hike"
                disp = f"+{bps_m.group(1)} bps (increase)"
            elif toks & CUT_WORDS:
                direction = "cut"
                disp = f"-{bps_m.group(1)} bps (reduction)"
            else:
                continue
            obs.append(
                _MetricObs(
                    metric="Policy Repo Rate Action (bps)",
                    normalized_value=f"{direction}:{float(bps_m.group(1)):.0f}",
                    display_value=disp,
                    direction=direction,
                    claim_id=claim.claim_id,
                    chunk_id=claim.cited_chunk_id,
                    doc_id=doc_id,
                    doc_title=doc_title,
                    published_date=pub_date,
                    period_label=period,
                )
            )
            break

    # 3. Other rate / macro percentage metrics
    metric_anchors = [
        ("Standing Deposit Facility (SDF) Rate", re.compile(r"(?:standing\s+deposit\s+facility|\bSDF\b)\s+rate", re.I)),
        ("Marginal Standing Facility (MSF) Rate", re.compile(r"(?:marginal\s+standing\s+facility|\bMSF\b)\s+rate", re.I)),
        ("CPI Inflation Projection", re.compile(r"CPI\s+inflation(?:\s+was\s+projected)?", re.I)),
        ("Real GDP Growth Projection", re.compile(r"real\s+(?:gross\s+domestic\s+product|GDP)\s+growth", re.I)),
        ("Priority Sector Lending (PSL) Share", re.compile(r"priority\s+sector\s+lending\s*\(?PSL\)?", re.I)),
    ]
    for metric_name, pat in metric_anchors:
        val = _extract_pct_for_anchor(text, pat)
        if val:
            norm = f"{float(val):.2f}%"
            obs.append(
                _MetricObs(
                    metric=metric_name,
                    normalized_value=norm,
                    display_value=norm,
                    direction="neutral",
                    claim_id=claim.claim_id,
                    chunk_id=claim.cited_chunk_id,
                    doc_id=doc_id,
                    doc_title=doc_title,
                    published_date=pub_date,
                    period_label=period,
                )
            )

    return obs


def detect_cross_source_conflicts(
    claims: list[ClaimVerification],
    retrieved_chunks: list[RetrievedChunk],
) -> list[CrossSourceConflict]:
    """Detect conflicting numbers, policy directions, or un-reconciled time periods across claims."""
    if len(claims) < 2:
        return []

    chunk_map = {rc.chunk.chunk_id: rc for rc in retrieved_chunks}
    by_metric: dict[str, list[_MetricObs]] = {}
    for c in claims:
        if c.verdict == "UNSUPPORTED":
            continue
        for ob in _extract_observations(c, chunk_map):
            by_metric.setdefault(ob.metric, []).append(ob)

    conflicts: list[CrossSourceConflict] = []
    conflicted_claim_ids: set[str] = set()

    for metric, items in by_metric.items():
        distinct_vals = {it.normalized_value for it in items}
        if len(distinct_vals) < 2:
            continue

        distinct_docs = {it.doc_id for it in items if it.doc_id}
        distinct_dates = {it.published_date for it in items if it.published_date}
        distinct_periods = {it.period_label for it in items}
        distinct_dirs = {it.direction for it in items if it.direction != "neutral"}

        if len(distinct_docs) > 1 or len(distinct_dates) > 1 or len(distinct_periods) > 1:
            ctype = "TEMPORAL_SHIFT" if (len(distinct_dates) > 1 or len(distinct_periods) > 1) else "CROSS_DOCUMENT_CONFLICT"
        else:
            ctype = "VALUE_DISCREPANCY"

        severity = "HIGH" if (len(distinct_dirs) > 1 or len(distinct_docs) > 1 or metric == "Policy Repo Rate") else "WARNING"

        # Deduplicate per (claim_id, normalized_value)
        seen_obs: set[tuple[str, str]] = set()
        values_observed = []
        for it in items:
            key = (it.claim_id, it.normalized_value)
            if key in seen_obs:
                continue
            seen_obs.add(key)
            conflicted_claim_ids.add(it.claim_id)
            values_observed.append(
                {
                    "value": it.display_value,
                    "claim_id": it.claim_id,
                    "chunk_id": it.chunk_id,
                    "doc_title": it.doc_title,
                    "published_date": it.published_date,
                    "period": it.period_label,
                }
            )

        summary_parts = [f"{v['value']} ({v['period']} — {v['doc_title']})" for v in values_observed]
        if ctype == "TEMPORAL_SHIFT":
            summary = (
                f"Temporal / source mismatch on {metric}: answer combines figures from distinct time horizons "
                f"({'; '.join(summary_parts)}). Verify which effective date applies before citing a single rate."
            )
        else:
            summary = (
                f"Value discrepancy on {metric}: retrieved passages report differing figures "
                f"({'; '.join(summary_parts)})."
            )

        conflicts.append(
            CrossSourceConflict(
                conflict_id=f"CONF-{len(conflicts) + 1:02d}",
                metric=metric,
                conflict_type=ctype,
                severity=severity,
                values_observed=values_observed,
                summary=summary,
            )
        )

    # Annotate affected claims so ClaimInspector visibly highlights them
    for c in claims:
        if c.claim_id in conflicted_claim_ids and "CROSS_SOURCE_TEMPORAL_CONFLICT" not in c.flagged_issues:
            c.flagged_issues.append("CROSS_SOURCE_TEMPORAL_CONFLICT")

    return conflicts
