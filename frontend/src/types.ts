export interface DocumentRecord {
  doc_id: string;
  title: string;
  issuer: string;
  doc_type: string;
  circular_number?: string | null;
  published_date?: string | null;
  source_url?: string | null;
  file_path: string;
  sha256: string;
  page_count: number;
  chunk_count: number;
}

export interface ChunkRecord {
  chunk_id: string;
  doc_id: string;
  doc_title: string;
  issuer: string;
  doc_type: string;
  circular_number?: string | null;
  chunk_index: number;
  page_number: number;
  section_heading: string;
  content: string;
  token_count: number;
  is_secondary_source: boolean;
  source_url?: string | null;
}

export interface RetrievedChunk {
  chunk: ChunkRecord;
  rrf_score: number;
  dense_score: number;
  bm25_score: number;
  matched_terms: string[];
}

export interface ClaimVerification {
  claim_id: string;
  claim_text: string;
  verdict: "SUPPORTED" | "PARTIALLY_SUPPORTED" | "UNSUPPORTED";
  confidence: number;
  entailment_score: number;
  numeric_fidelity: number;
  cited_chunk_id?: string | null;
  cited_doc_title?: string | null;
  cited_page?: number | null;
  evidence_quote?: string | null;
  explanation: string;
  flagged_issues: string[];
}

export interface CrossSourceConflict {
  conflict_id: string;
  metric: string;
  conflict_type: "TEMPORAL_SHIFT" | "VALUE_DISCREPANCY" | "CROSS_DOCUMENT_CONFLICT";
  severity: "WARNING" | "HIGH";
  values_observed: Array<{
    value: string;
    claim_id: string;
    chunk_id?: string | null;
    doc_title: string;
    published_date?: string | null;
    period: string;
  }>;
  summary: string;
}

export interface TrustBreakdown {
  trust_score: number;
  hallucination_risk: "LOW" | "MEDIUM" | "HIGH" | "ABSTAINED";
  faithfulness_score: number;
  citation_coverage: number;
  numeric_fidelity: number;
  retrieval_confidence: number;
  cross_source_consistency: number;
  supported_count: number;
  partial_count: number;
  unsupported_count: number;
  conflicts: CrossSourceConflict[];
  abstained: boolean;
  abstain_reason?: string | null;
}

export interface AgentStep {
  step_number: number;
  action: string;
  tool_name: string;
  status: "completed" | "triggered_fallback" | "abstained" | "skipped";
  detail: string;
  latency_ms: number;
}

export interface QueryResponse {
  query: string;
  answer: string;
  trust: TrustBreakdown;
  claims: ClaimVerification[];
  retrieved_chunks: RetrievedChunk[];
  agent_trace: AgentStep[];
  used_secondary_source: boolean;
  generation_mode: string;
  total_latency_ms: number;
}

export interface HealthInfo {
  status: string;
  documents_indexed: number;
  chunks_indexed: number;
  llm_provider: string;
  vector_backend: string;
}

export interface EvalCategoryRow {
  category: string;
  count: number;
  baseline_accuracy_pct: number;
  verified_accuracy_pct: number;
  baseline_faithfulness_pct: number;
  verified_faithfulness_pct: number;
}

export interface EvalCaseResult {
  case_id: string;
  category: string;
  question: string;
  expected_answer: string;
  is_answerable: boolean;
  baseline_answer: string;
  baseline_faithfulness: number;
  baseline_accuracy: number;
  baseline_hallucinated: boolean;
  verified_answer: string;
  verified_trust_score: number;
  verified_faithfulness: number;
  verified_accuracy: number;
  verified_hallucinated: boolean;
  used_secondary_fallback: boolean;
  abstained: boolean;
}

export interface EvalResponse {
  available: boolean;
  total_cases?: number;
  answerable_cases?: number;
  unanswerable_cases?: number;
  baseline?: {
    overall_accuracy_pct: number;
    answerable_accuracy_pct: number;
    faithfulness_pct: number;
    hallucination_rate_pct: number;
    abstention_accuracy_pct: number;
    secondary_fallback_accuracy_pct: number;
  };
  verified_agentic?: {
    overall_accuracy_pct: number;
    answerable_accuracy_pct: number;
    faithfulness_pct: number;
    hallucination_rate_pct: number;
    abstention_accuracy_pct: number;
    secondary_fallback_accuracy_pct: number;
    secondary_fallback_trigger_rate_pct: number;
    mean_trust_score_answerable: number;
  };
  by_category?: EvalCategoryRow[];
  cases?: EvalCaseResult[];
}
