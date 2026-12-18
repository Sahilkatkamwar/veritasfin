-- Production PostgreSQL + pgvector Schema for Financial Document RAG
-- Supports hybrid dense vector search (HNSW) + PostgreSQL full-text BM25-style ranking (GIN)
-- plus full audit logging of claims, citations, and trust scores for regulated-industry compliance.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS documents (
    doc_id          TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    issuer          TEXT NOT NULL,          -- e.g., 'RBI', 'SEBI', 'HDFC Bank', 'Infosys'
    doc_type        TEXT NOT NULL,          -- 'RBI Circular' | 'SEBI Disclosure' | 'Annual Report'
    circular_number TEXT,
    published_date  TEXT,
    source_url      TEXT,
    file_path       TEXT NOT NULL,
    sha256          TEXT NOT NULL,
    page_count      INTEGER NOT NULL DEFAULT 1,
    chunk_count     INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id        TEXT PRIMARY KEY,
    doc_id          TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL,
    page_number     INTEGER NOT NULL DEFAULT 1,
    section_heading TEXT NOT NULL DEFAULT '',
    content         TEXT NOT NULL,
    token_count     INTEGER NOT NULL,
    char_start      INTEGER NOT NULL DEFAULT 0,
    char_end        INTEGER NOT NULL DEFAULT 0,
    embedding       vector(384),            -- Dense semantic vector
    tsv             tsvector GENERATED ALWAYS AS (to_tsvector('english', section_heading || ' ' || content)) STORED,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON document_chunks (doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON document_chunks USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Compliance Audit Log: every RAG answer, its trust score, and claim-level verification is persisted
CREATE TABLE IF NOT EXISTS query_audit_log (
    audit_id            UUID PRIMARY KEY,
    query_text          TEXT NOT NULL,
    answer_text         TEXT NOT NULL,
    trust_score         NUMERIC(5,2) NOT NULL,
    hallucination_risk  TEXT NOT NULL,       -- 'LOW' | 'MEDIUM' | 'HIGH' | 'ABSTAINED'
    supported_claims    INTEGER NOT NULL,
    partial_claims      INTEGER NOT NULL,
    unsupported_claims  INTEGER NOT NULL,
    agent_tools_used    JSONB NOT NULL DEFAULT '[]'::jsonb,
    claim_breakdown     JSONB NOT NULL DEFAULT '[]'::jsonb,
    latency_ms          INTEGER NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
