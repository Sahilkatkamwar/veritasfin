"""Agentic RAG Orchestrator with confidence gating, secondary-source fallback, and trust verification."""

from __future__ import annotations

import time
import uuid

from src.agent.tools import (
    tool_primary_corpus_search,
    tool_quantitative_context_check,
    tool_secondary_regulatory_lookup,
)
from src.config import settings
from src.llm.generator import generate_grounded_answer
from src.models import AgentStep, QueryRequest, QueryResponse
from src.retrieval.hybrid_retriever import HybridRetriever
from src.trust.claim_verifier import verify_claims
from src.trust.consistency_checker import detect_cross_source_conflicts
from src.trust.trust_scorer import compute_trust_breakdown


class FinancialTrustAgent:
    """Multi-step Agentic RAG pipeline with confidence-gated fallback & claim verification."""

    def __init__(self, retriever: HybridRetriever) -> None:
        self.retriever = retriever

    def run(self, req: QueryRequest, log_audit: bool = True) -> QueryResponse:
        t_start = time.perf_counter()
        trace: list[AgentStep] = []

        # Step 1: Hybrid Dense + BM25 Search over primary corpus
        t0 = time.perf_counter()
        retrieved, confidence = tool_primary_corpus_search(
            retriever=self.retriever,
            query=req.query,
            top_k=req.top_k,
            doc_type_filter=req.doc_type_filter,
        )
        trace.append(
            AgentStep(
                step_number=1,
                action="Primary Corpus Hybrid Retrieval (Dense + BM25 RRF)",
                tool_name="primary_corpus_hybrid_search",
                status="completed",
                detail=(
                    f"Retrieved {len(retrieved)} chunks across {len({r.chunk.doc_id for r in retrieved})} document(s). "
                    f"Primary retrieval confidence: {confidence * 100:.1f}%."
                ),
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
            )
        )

        # Step 2: Confidence Gate & Agentic Secondary-Source Fallback
        used_secondary = False
        t1 = time.perf_counter()
        primary_ecov, _ = self.retriever.compute_query_entity_coverage(req.query, retrieved[:3])
        if req.enable_agent_fallback and (confidence < settings.agent_confidence_threshold or primary_ecov < 0.75):
            secondary_hits = tool_secondary_regulatory_lookup(req.query, top_k=2)
            if secondary_hits:
                used_secondary = True
                retrieved = secondary_hits + retrieved[: max(1, req.top_k - len(secondary_hits))]
                # Re-calibrate confidence upward only if secondary source has strong lexical match
                sec_conf = max(s.dense_score for s in secondary_hits)
                confidence = round(max(confidence, min(0.82, 0.35 + 0.65 * sec_conf)), 4)
                trace.append(
                    AgentStep(
                        step_number=2,
                        action="Low Primary Confidence -> Queried Secondary Regulatory Feed",
                        tool_name="secondary_regulatory_feed_lookup",
                        status="triggered_fallback",
                        detail=(
                            f"Primary confidence below {settings.agent_confidence_threshold * 100:.0f}% threshold; "
                            f"fetched {len(secondary_hits)} authoritative record(s) from Secondary Regulatory Feed."
                        ),
                        latency_ms=round((time.perf_counter() - t1) * 1000, 1),
                    )
                )
            else:
                trace.append(
                    AgentStep(
                        step_number=2,
                        action="Low Primary Confidence -> Checked Secondary Feed (No Match)",
                        tool_name="secondary_regulatory_feed_lookup",
                        status="completed",
                        detail="Secondary regulatory feed yielded no high-confidence match; proceeding to strict verification.",
                        latency_ms=round((time.perf_counter() - t1) * 1000, 1),
                    )
                )
        else:
            trace.append(
                AgentStep(
                    step_number=2,
                    action="Confidence Gate Passed (No Fallback Required)",
                    tool_name="confidence_gate",
                    status="skipped",
                    detail=(
                        f"Primary retrieval confidence ({confidence * 100:.1f}%) meets threshold "
                        f"({settings.agent_confidence_threshold * 100:.0f}%)."
                    ),
                    latency_ms=round((time.perf_counter() - t1) * 1000, 1),
                )
            )

        # Step 3: Quantitative Anchor Extraction
        t2 = time.perf_counter()
        quant_note = tool_quantitative_context_check(req.query, retrieved)
        trace.append(
            AgentStep(
                step_number=3,
                action="Extract Quantitative & Regulatory Anchors",
                tool_name="financial_calculation_audit",
                status="completed",
                detail=quant_note,
                latency_ms=round((time.perf_counter() - t2) * 1000, 1),
            )
        )

        # Step 4: Grounded Answer Synthesis
        entity_cov, missing_entities = self.retriever.compute_query_entity_coverage(req.query, retrieved[:4])
        t3 = time.perf_counter()
        if (confidence < 0.16 or entity_cov < 0.40) and req.strict_trust_mode:
            answer = (
                "Abstained: The indexed financial and regulatory documents (and secondary regulatory feed) "
                f"do not cover key queried entities ({', '.join(missing_entities[:5]) or 'out-of-scope topic'}). "
                "Refusing to generate an ungrounded financial answer."
            )
            gen_mode = "trust-gate-early-abstention"
        else:
            answer, gen_mode = generate_grounded_answer(
                query=req.query,
                chunks=retrieved,
                inject_unverified_claim_demo=req.inject_unverified_claim_demo,
            )
        trace.append(
            AgentStep(
                step_number=4,
                action="Grounded Response Synthesis",
                tool_name=gen_mode,
                status="abstained" if gen_mode == "trust-gate-early-abstention" else "completed",
                detail=(
                    f"Entity coverage={entity_cov * 100:.0f}%. "
                    + (f"Abstained due to missing entities: {', '.join(missing_entities[:4])}." if gen_mode == "trust-gate-early-abstention" else f"Synthesized candidate response using {gen_mode}.")
                ),
                latency_ms=round((time.perf_counter() - t3) * 1000, 1),
            )
        )

        # Step 5: Claim-Level Entailment, Numeric Fidelity & Cross-Source Consistency Verification
        t4 = time.perf_counter()
        if gen_mode == "trust-gate-early-abstention":
            claims = []
            conflicts = []
        else:
            claims = verify_claims(answer_text=answer, retrieved_chunks=retrieved)
            conflicts = detect_cross_source_conflicts(claims=claims, retrieved_chunks=retrieved)

        trust = compute_trust_breakdown(
            claims=claims,
            retrieval_confidence=confidence,
            strict_trust_mode=req.strict_trust_mode,
            query_entity_coverage=entity_cov,
            missing_entities=missing_entities,
            conflicts=conflicts,
        )

        # If strict trust mode triggered post-generation abstention, replace answer cleanly while preserving claims audit
        if trust.abstained and gen_mode != "trust-gate-early-abstention":
            answer = (
                f"Abstained (Trust Score {trust.trust_score:.1f}%): The generated response could not be "
                f"sufficiently verified against retrieved source documents ({trust.unsupported_count} unsupported "
                f"claim(s) flagged). Review the Claim Audit below for details."
            )
        elif conflicts and not trust.abstained:
            conflict_notes = "; ".join(c.summary for c in conflicts)
            answer = f"{answer}\n\nReconciliation Flag: {conflict_notes}"

        trace.append(
            AgentStep(
                step_number=5,
                action="Claim Citation & Cross-Source Consistency Audit",
                tool_name="claim_and_consistency_verifier",
                status="abstained" if trust.abstained else "completed",
                detail=(
                    f"Trust Score: {trust.trust_score:.1f}% ({trust.hallucination_risk} risk) — "
                    f"{trust.supported_count} supported, {trust.partial_count} partial, "
                    f"{trust.unsupported_count} flagged, {len(conflicts)} cross-source/temporal conflict(s)."
                ),
                latency_ms=round((time.perf_counter() - t4) * 1000, 1),
            )
        )

        total_ms = round((time.perf_counter() - t_start) * 1000, 1)

        if log_audit:
            self.retriever.store.log_audit(
                audit_id=str(uuid.uuid4()),
                query_text=req.query,
                trust_score=trust.trust_score,
                hallucination_risk=trust.hallucination_risk,
                supported=trust.supported_count,
                partial=trust.partial_count,
                unsupported=trust.unsupported_count,
                used_secondary=used_secondary,
                latency_ms=total_ms,
            )

        return QueryResponse(
            query=req.query,
            answer=answer,
            trust=trust,
            claims=claims,
            retrieved_chunks=retrieved,
            agent_trace=trace,
            used_secondary_source=used_secondary,
            generation_mode=gen_mode,
            total_latency_ms=total_ms,
        )
