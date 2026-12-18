# VeritasFin — Financial Document RAG with Hallucination & Trust Scoring

**Live Demo:** [https://veritasfin.onrender.com/](https://veritasfin-1.onrender.com/) *(Render free instance — allow ~30–50s on first load if spun down)*

> **Regulated industries need AI they can trust, not just AI that sounds right.**  
> In financial compliance, lending, and capital markets, a confident hallucination (wrong repo rate, misquoted net-worth threshold, or fabricated circular clause) is worse than no answer at all.

VeritasFin is an end-to-end **raw Financial Document RAG system** built without LangChain/LlamaIndex abstractions, engineered specifically around **claim-level citation verification, numeric fidelity auditing, agentic secondary-source fallback, and strict abstention gating**.

---

## Measured Evaluation Results (40-Question Benchmark)

Evaluated on [`eval/eval_dataset.json`](eval/eval_dataset.json) across **40 hand-crafted Q&A pairs** (31 answerable regulatory/numeric/synthesis/fallback questions across 15 real RBI & SEBI documents + 9 out-of-scope adversarial questions):

| Metric | Baseline Naive RAG | **VeritasFin Trust-Verified Agentic RAG** | Delta |
|---|---:|---:|---:|
| **Overall Answer Accuracy** | 41.0% | **90.6%** | **+49.6 pts** |
| **Answerable Question Accuracy** | 52.8% | **87.9%** | **+35.1 pts** |
| **Claim Faithfulness** | 77.5% | **99.6%** | **+22.1 pts** |
| **Hallucination Rate** | 22.5% | **0.0%** | **-22.5 pts** |
| **Unanswerable Abstention Accuracy** | 0.0% | **100.0%** | **+100.0 pts** |
| **Agent Secondary Fallback Accuracy** | 4.6% | **100.0%** | **+95.4 pts** |
| **Mean Trust Score (Answerable)** | — | **96.2%** | — |

### Breakdown by Category
- **Direct Regulatory & Numeric (15 Qs):** `53.8% -> 84.4%` accuracy (`99.5%` faithfulness)
- **Multi-Passage Synthesis (10 Qs):** `80.3% -> 85.9%` accuracy (`99.4%` faithfulness)
- **Agent Secondary Fallback (6 Qs):** `4.6% -> 100.0%` accuracy (`100%` fallback trigger precision)
- **Unanswerable / Adversarial (9 Qs):** `0.0% -> 100.0%` safe abstention (`0%` fabricated answers)

Reproduce the benchmark anytime:
```bash
python scripts/run_eval.py
```

---

## Real Public Corpus (15 Official RBI & SEBI Documents, 610 Chunks)

Reproducibly fetched via [`scripts/fetch_corpus.py`](scripts/fetch_corpus.py) into `data/raw/` with SHA-256 verification in [`data/corpus_manifest.json`](data/corpus_manifest.json):

- **RBI Circulars & Directions (6):**
  - Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026 (`RBI/2026-27/327`)
  - Non-resident Investment in Debt Instruments Directions, 2026 (`RBI/FMRD/2026-27/481`)
  - Commercial Banks – Branch Authorisation Amendment Directions, 2026 (`RBI/2026-27/332`)
  - Risk Management & Inter-Bank Dealings – Foreign Exchange Risk Reserve (FERR) Amendment (`RBI/2026-27/320`)
  - Universal Banks – Licensing Amendment Guidelines, 2026 (`RBI/DOR/2026-27/321`)
  - Liquidity Adjustment Facility (LAF) – Policy Repo, SDF & MSF Rate Change (`RBI/2026-27/322`)
- **SEBI Regulatory Circulars (5 PDFs):**
  - BRSR Core – Framework for Assurance & ESG Disclosures for Value Chain (`SEBI/HO/CFD/CFD-SEC-2/P/CIR/2023/122`)
  - Periodic Reporting Format for Credit Rating Agencies (`SEBI/HO/DDHS/.../106293`)
  - Executive Remuneration Disclosures by Mutual Funds / AMCs (`SEBI/HO/IMD/.../106292`)
  - Strengthening BCP & Disaster Recovery (DR) of Market Infrastructure Institutions (`SEBI/HO/MRD/.../83903`)
  - Electronic Gold Receipts (EGR) & Bullion Vaulting SOP (`SEBI/HO/CDMRD/.../106309`)
- **RBI Annual Report 2025–26 Chapters (4):**
  - Chapter III: Monetary Policy Operations
  - Chapter IV: Credit Delivery and Financial Inclusion
  - Chapter VI: Regulation, Supervision and Financial Stability
  - Chapter XII: The Reserve Bank's Accounts (Balance Sheet, Income & Surplus)

---

## Architecture

```
User Query
   │
   ▼
[1] Primary Hybrid Retriever (Raw Python)
    ├── Dense Semantic Vectors (Word+Char TF-IDF + 256-d TruncatedSVD)
    ├── Raw Okapi BM25 (financial tokenizer preserving rates, %, circular IDs)
    └── Reciprocal Rank Fusion (RRF) + Query-Entity Grounding Check
   │
   ▼
[2] Agent Confidence Gate
    ├── Confidence >= 0.45 & Entity Coverage >= 75% ──► Skip fallback
    └── Low confidence / missing regulatory term ──────► [Tool] Secondary Regulatory Feed Lookup
   │
   ▼
[3] Quantitative Anchor Audit + Grounded Synthesis
    ├── Zero-key local neural-extractive MMR synthesizer (default)
    └── Optional OpenAI / Anthropic / OpenRouter / Ollama LLM mode
   │
   ▼
[4] Trust & Citation Verification Layer (The Differentiator)
    ├── Claim Decomposition (atomic factual statements)
    ├── Sentence-Window Entailment Scoring (token recall + bigrams + cosine)
    ├── Financial Numeric & Identifier Fidelity (flags any unverified %, ₹, bps, ID)
    ├── Polarity / Negation Conflict Detection
    └── Calibrated Trust Score (0–100%) + Strict Abstention Gate
```

### PostgreSQL + `pgvector` Production Parity
- Zero-setup local mode runs immediately on embedded SQLite + NumPy (`data/finrag.db`).
- Production PostgreSQL + `pgvector` DDL with HNSW vector index, GIN full-text `tsvector` index, and compliance `query_audit_log` table is provided in [`sql/schema_pgvector.sql`](sql/schema_pgvector.sql).

---

## Quick Start

### 1. Setup Backend & Index
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# (Optional) Re-fetch the 15 official RBI & SEBI documents
python scripts/fetch_corpus.py

# Run unit & API integration tests
pytest -v
```

### 2. Build Frontend & Launch Unified Workbench
```bash
cd frontend
npm install
npm run build
cd ..

uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000** in your browser.

For frontend hot-reload development (`:5173` proxying `/api` to `:8000`):
```bash
# Terminal 1
uvicorn src.api.main:app --reload --port 8000
# Terminal 2
cd frontend && npm run dev
```

### 3. Optional External LLM Configuration
VeritasFin works 100% offline with zero API keys via its local neural-extractive synthesizer. To enable generative synthesis via an external LLM, copy `.env.example` to `.env` and set `LLM_PROVIDER` (`openai`, `anthropic`, `openrouter`, or `ollama`) alongside your API key.
