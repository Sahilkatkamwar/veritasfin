"""Pydantic data models for documents, chunks, claims, trust scores, and agent traces."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class DocumentRecord(BaseModel):
    doc_id: str
    title: str
    issuer: str
    doc_type: str
    circular_number: Optional[str] = None
    published_date: Optional[str] = None
    source_url: Optional[str] = None
    file_path: str
    sha256: str
    page_count: int = 1
    chunk_count: int = 0


class ChunkRecord(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str
    issuer: str
    doc_type: str
    circular_number: Optional[str] = None
    published_date: Optional[str] = None
    chunk_index: int
    page_number: int = 1
    section_heading: str = "General"
    content: str
    token_count: int
    is_secondary_source: bool = False
    source_url: Optional[str] = None


class RetrievedChunk(BaseModel):
    chunk: ChunkRecord
    rrf_score: float
    dense_score: float
    bm25_score: float
    matched_terms: list[str] = Field(default_factory=list)


class ClaimVerification(BaseModel):
    claim_id: str
    claim_text: str
    verdict: Literal["SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED"]
    confidence: float = Field(ge=0.0, le=1.0)
    entailment_score: float = Field(ge=0.0, le=1.0)
    numeric_fidelity: float = Field(ge=0.0, le=1.0)
    cited_chunk_id: Optional[str] = None
    cited_doc_title: Optional[str] = None
    cited_page: Optional[int] = None
    evidence_quote: Optional[str] = None
    explanation: str
    flagged_issues: list[str] = Field(default_factory=list)


class CrossSourceConflict(BaseModel):
    conflict_id: str
    metric: str
    conflict_type: Literal["TEMPORAL_SHIFT", "VALUE_DISCREPANCY", "CROSS_DOCUMENT_CONFLICT"]
    severity: Literal["WARNING", "HIGH"]
    values_observed: list[dict] = Field(default_factory=list)
    summary: str


class TrustBreakdown(BaseModel):
    trust_score: float = Field(ge=0.0, le=100.0)
    hallucination_risk: Literal["LOW", "MEDIUM", "HIGH", "ABSTAINED"]
    faithfulness_score: float = Field(ge=0.0, le=100.0)
    citation_coverage: float = Field(ge=0.0, le=100.0)
    numeric_fidelity: float = Field(ge=0.0, le=100.0)
    retrieval_confidence: float = Field(ge=0.0, le=100.0)
    cross_source_consistency: float = Field(default=100.0, ge=0.0, le=100.0)
    supported_count: int
    partial_count: int
    unsupported_count: int
    conflicts: list[CrossSourceConflict] = Field(default_factory=list)
    abstained: bool = False
    abstain_reason: Optional[str] = None


class AgentStep(BaseModel):
    step_number: int
    action: str
    tool_name: str
    status: Literal["completed", "triggered_fallback", "abstained", "skipped"]
    detail: str
    latency_ms: float


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=12)
    doc_type_filter: Optional[str] = None
    enable_agent_fallback: bool = True
    strict_trust_mode: bool = True
    inject_unverified_claim_demo: bool = False


class QueryResponse(BaseModel):
    query: str
    answer: str
    trust: TrustBreakdown
    claims: list[ClaimVerification]
    retrieved_chunks: list[RetrievedChunk]
    agent_trace: list[AgentStep]
    used_secondary_source: bool = False
    generation_mode: str
    total_latency_ms: float


class EvalCaseResult(BaseModel):
    case_id: str
    category: str
    question: str
    expected_answer: str
    is_answerable: bool
    baseline_answer: str
    baseline_faithfulness: float
    baseline_accuracy: float
    baseline_hallucinated: bool
    verified_answer: str
    verified_trust_score: float
    verified_faithfulness: float
    verified_accuracy: float
    verified_hallucinated: bool
    used_secondary_fallback: bool
    abstained: bool
