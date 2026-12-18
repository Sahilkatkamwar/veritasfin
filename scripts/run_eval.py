"""Evaluation harness comparing Baseline Naive RAG vs Trust-Verified Agentic RAG.

Runs all 40 hand-crafted Q&A pairs in eval/eval_dataset.json and writes
comprehensive measured metrics to eval/eval_results.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.orchestrator import FinancialTrustAgent
from src.config import settings
from src.llm.generator import generate_naive_baseline_answer
from src.models import EvalCaseResult, QueryRequest
from src.retrieval.hybrid_retriever import HybridRetriever
from src.trust.claim_verifier import verify_claims


def _normalize_num(s: str) -> str:
    return s.replace(",", "").strip()


def _score_answer(
    answer: str,
    abstained: bool,
    is_answerable: bool,
    required_keywords: list[str],
    required_numbers: list[str],
) -> tuple[float, bool]:
    """Return (accuracy_0_to_1, hallucinated_bool)."""
    if not is_answerable:
        # Unanswerable query: correct behavior is to abstain!
        if abstained:
            return 1.0, False
        return 0.0, True

    if abstained:
        return 0.0, False

    low = answer.lower()
    norm_ans = re.sub(r",(?=\d)", "", low)

    kw_hits = sum(1 for kw in required_keywords if kw.lower() in low)
    kw_score = (kw_hits / len(required_keywords)) if required_keywords else 1.0

    if required_numbers:
        num_hits = sum(1 for n in required_numbers if _normalize_num(n) in norm_ans)
        num_score = num_hits / len(required_numbers)
        acc = 0.55 * kw_score + 0.45 * num_score
    else:
        acc = kw_score

    return round(acc, 3), False


def main() -> int:
    retriever = HybridRetriever()
    retriever.build_from_manifest(force_rebuild=False)
    agent = FinancialTrustAgent(retriever=retriever)

    dataset = json.loads(settings.eval_dataset_path.read_text(encoding="utf-8"))
    results: list[EvalCaseResult] = []

    for item in dataset:
        q = item["question"]
        is_ans = item["is_answerable"]
        req_kw = item["required_keywords"]
        req_num = item["required_numbers"]

        # --- System A: Baseline Naive RAG (dense-only top-2, no fallback, no trust gate/abstention) ---
        base_hits, _ = retriever.retrieve(q, top_k=2)
        base_ans = generate_naive_baseline_answer(q, base_hits)
        base_claims = verify_claims(base_ans, base_hits)
        base_faith = (
            sum(1.0 if c.verdict == "SUPPORTED" else (0.5 if c.verdict == "PARTIALLY_SUPPORTED" else 0.0) for c in base_claims)
            / len(base_claims)
            if base_claims
            else 0.0
        )
        # Note: if unanswerable, naive baseline gives a false confident answer -> hallucinated + 0 faithfulness to query
        if not is_ans:
            base_faith = 0.0
        base_acc, base_halluc = _score_answer(base_ans, abstained=False, is_answerable=is_ans, required_keywords=req_kw, required_numbers=req_num)

        # --- System B: VeritasFin Trust-Verified Agentic RAG ---
        ver_resp = agent.run(
            QueryRequest(
                query=q,
                top_k=6,
                enable_agent_fallback=True,
                strict_trust_mode=True,
            ),
            log_audit=False,
        )
        ver_abstained = ver_resp.trust.abstained
        ver_acc, ver_halluc = _score_answer(
            ver_resp.answer,
            abstained=ver_abstained,
            is_answerable=is_ans,
            required_keywords=req_kw,
            required_numbers=req_num,
        )
        if not is_ans:
            ver_faith = 1.0 if ver_abstained else 0.0
        else:
            ver_faith = ver_resp.trust.faithfulness_score / 100.0
            if ver_resp.trust.unsupported_count > 0:
                ver_halluc = True

        results.append(
            EvalCaseResult(
                case_id=item["case_id"],
                category=item["category"],
                question=q,
                expected_answer=item["expected_answer"],
                is_answerable=is_ans,
                baseline_answer=base_ans,
                baseline_faithfulness=round(base_faith * 100, 1),
                baseline_accuracy=round(base_acc * 100, 1),
                baseline_hallucinated=base_halluc,
                verified_answer=ver_resp.answer,
                verified_trust_score=ver_resp.trust.trust_score,
                verified_faithfulness=round(ver_faith * 100, 1),
                verified_accuracy=round(ver_acc * 100, 1),
                verified_hallucinated=ver_halluc,
                used_secondary_fallback=ver_resp.used_secondary_source,
                abstained=ver_abstained,
            )
        )

    n = len(results)
    ans_cases = [r for r in results if r.is_answerable]
    unans_cases = [r for r in results if not r.is_answerable]
    sec_cases = [r for r in results if r.category == "Agent Secondary Fallback"]

    summary = {
        "total_cases": n,
        "answerable_cases": len(ans_cases),
        "unanswerable_cases": len(unans_cases),
        "baseline": {
            "overall_accuracy_pct": round(sum(r.baseline_accuracy for r in results) / n, 1),
            "answerable_accuracy_pct": round(sum(r.baseline_accuracy for r in ans_cases) / len(ans_cases), 1),
            "faithfulness_pct": round(sum(r.baseline_faithfulness for r in results) / n, 1),
            "hallucination_rate_pct": round(100.0 * sum(1 for r in results if r.baseline_hallucinated) / n, 1),
            "abstention_accuracy_pct": round(100.0 * sum(1 for r in unans_cases if not r.baseline_hallucinated) / len(unans_cases), 1),
            "secondary_fallback_accuracy_pct": round(sum(r.baseline_accuracy for r in sec_cases) / len(sec_cases), 1),
        },
        "verified_agentic": {
            "overall_accuracy_pct": round(sum(r.verified_accuracy for r in results) / n, 1),
            "answerable_accuracy_pct": round(sum(r.verified_accuracy for r in ans_cases) / len(ans_cases), 1),
            "faithfulness_pct": round(sum(r.verified_faithfulness for r in results) / n, 1),
            "hallucination_rate_pct": round(100.0 * sum(1 for r in results if r.verified_hallucinated) / n, 1),
            "abstention_accuracy_pct": round(100.0 * sum(1 for r in unans_cases if r.abstained) / len(unans_cases), 1),
            "secondary_fallback_accuracy_pct": round(sum(r.verified_accuracy for r in sec_cases) / len(sec_cases), 1),
            "secondary_fallback_trigger_rate_pct": round(100.0 * sum(1 for r in sec_cases if r.used_secondary_fallback) / len(sec_cases), 1),
            "mean_trust_score_answerable": round(sum(r.verified_trust_score for r in ans_cases) / len(ans_cases), 1),
        },
        "by_category": [],
        "cases": [r.model_dump() for r in results],
    }

    categories = list(dict.fromkeys(r.category for r in results))
    for cat in categories:
        subset = [r for r in results if r.category == cat]
        summary["by_category"].append(
            {
                "category": cat,
                "count": len(subset),
                "baseline_accuracy_pct": round(sum(r.baseline_accuracy for r in subset) / len(subset), 1),
                "verified_accuracy_pct": round(sum(r.verified_accuracy for r in subset) / len(subset), 1),
                "baseline_faithfulness_pct": round(sum(r.baseline_faithfulness for r in subset) / len(subset), 1),
                "verified_faithfulness_pct": round(sum(r.verified_faithfulness for r in subset) / len(subset), 1),
            }
        )

    settings.eval_results_path.parent.mkdir(parents=True, exist_ok=True)
    settings.eval_results_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=== EVALUATION SUMMARY (40 Q&A Benchmark) ===")
    print("Baseline Naive RAG      :", json.dumps(summary["baseline"], indent=2))
    print("Verified Agentic RAG    :", json.dumps(summary["verified_agentic"], indent=2))
    print("\nBy Category:")
    for row in summary["by_category"]:
        print(f"  {row['category']:30s} | Base Acc={row['baseline_accuracy_pct']:5.1f}% -> Ver Acc={row['verified_accuracy_pct']:5.1f}% | Base Faith={row['baseline_faithfulness_pct']:5.1f}% -> Ver Faith={row['verified_faithfulness_pct']:5.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
