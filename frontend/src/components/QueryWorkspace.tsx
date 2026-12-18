import React, { useState } from "react";
import { AlertCircle, AlertTriangle, Beaker, Filter, Search, Shield, Sparkles } from "lucide-react";
import type { ClaimVerification, QueryResponse } from "../types";
import { TrustGauge } from "./TrustGauge";
import { ClaimInspector } from "./ClaimInspector";
import { EvidencePanel } from "./EvidencePanel";
import { AgentTraceView } from "./AgentTraceView";

const SAMPLE_QUERIES = [
  {
    label: "RBI Responsible AI (Seven Sutras)",
    query:
      "What are the Seven Sutras in RBI's Guidance on Responsible Adoption of Artificial Intelligence (RAAI)?",
    tag: "Primary Corpus",
  },
  {
    label: "LAF Repo, SDF & MSF Rates",
    query:
      "In RBI LAF circular dated December 04, 2026, what were the revised policy repo rate, SDF rate, and MSF rate?",
    tag: "Numeric Fidelity",
  },
  {
    label: "SEBI BRSR Core Glide Path",
    query:
      "Under SEBI's BRSR Core circular, what is the glide path for reasonable assurance applicability from FY 2023-24 to FY 2026-27?",
    tag: "SEBI ESG",
  },
  {
    label: "NBFC Scale Based Regulation (Agent Fallback)",
    query:
      "What are the four NBFC layers under RBI Scale Based Regulation (SBR) and their asset-size thresholds?",
    tag: "Agent Fallback",
  },
  {
    label: "Out-of-Scope Adversarial Test",
    query: "What was Tesla's Q3 2025 gross margin on Cybertruck battery packs?",
    tag: "Abstention Test",
  },
];

export const QueryWorkspace: React.FC = () => {
  const [query, setQuery] = useState(SAMPLE_QUERIES[0].query);
  const [docTypeFilter, setDocTypeFilter] = useState("ALL");
  const [strictTrust, setStrictTrust] = useState(true);
  const [enableFallback, setEnableFallback] = useState(true);
  const [injectProbe, setInjectProbe] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [selectedClaim, setSelectedClaim] = useState<ClaimVerification | null>(null);

  const runQuery = async (overrideQuery?: string, overrideProbe?: boolean) => {
    const activeQ = (overrideQuery ?? query).trim();
    if (activeQ.length < 3) return;
    setLoading(true);
    setError(null);
    setSelectedClaim(null);
    try {
      const resp = await fetch("/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: activeQ,
          top_k: 6,
          doc_type_filter: docTypeFilter === "ALL" ? null : docTypeFilter,
          enable_agent_fallback: enableFallback,
          strict_trust_mode: strictTrust,
          inject_unverified_claim_demo: overrideProbe ?? injectProbe,
        }),
      });
      if (!resp.ok) {
        throw new Error(`API error (${resp.status}): ${await resp.text()}`);
      }
      const data: QueryResponse = await resp.json();
      setResult(data);
      if (data.claims.length > 0) {
        setSelectedClaim(data.claims[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to query RAG pipeline.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Query Command Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h1 className="text-base font-semibold text-slate-900">
              Financial Compliance &amp; Filing Audit Query
            </h1>
            <p className="text-xs text-slate-500">
              Answers are grounded in retrieved RBI/SEBI documents and verified claim-by-claim for
              numeric &amp; citation integrity.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Filter className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={docTypeFilter}
              onChange={(e) => setDocTypeFilter(e.target.value)}
              className="text-xs bg-slate-50 border border-slate-200 rounded-md px-2.5 py-1.5 text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            >
              <option value="ALL">All Document Types</option>
              <option value="RBI Circular">RBI Circulars</option>
              <option value="SEBI Disclosure">SEBI Disclosures</option>
              <option value="Annual Report">Annual Reports</option>
            </select>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            runQuery();
          }}
          className="flex flex-col sm:flex-row gap-2.5"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about RBI circulars, SEBI BRSR/MII/AMC rules, or RBI Annual Report figures..."
              className="w-full pl-10 pr-4 py-2.5 text-sm bg-slate-50/60 border border-slate-300 rounded-lg text-slate-900 placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-700/20 focus:border-blue-700"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-5 py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-sm font-medium transition-colors cursor-pointer shrink-0 flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <span className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Verifying...
              </>
            ) : (
              <>
                <Shield className="w-4 h-4 text-emerald-400" />
                Run Verified Query
              </>
            )}
          </button>
        </form>

        {/* Controls & Presets */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1 border-t border-slate-100">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-medium text-slate-400 mr-1">Presets:</span>
            {SAMPLE_QUERIES.map((sq) => (
              <button
                key={sq.label}
                type="button"
                onClick={() => {
                  setQuery(sq.query);
                  runQuery(sq.query);
                }}
                className="text-xs px-2.5 py-1 rounded-md bg-slate-100 hover:bg-slate-200/80 text-slate-700 transition-colors cursor-pointer inline-flex items-center gap-1.5"
              >
                <span>{sq.label}</span>
                <span className="text-[10px] font-mono text-slate-500">[{sq.tag}]</span>
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={strictTrust}
                onChange={(e) => setStrictTrust(e.target.checked)}
                className="rounded border-slate-300 text-slate-900 focus:ring-slate-900"
              />
              <span>Strict Abstention Gate</span>
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={enableFallback}
                onChange={(e) => setEnableFallback(e.target.checked)}
                className="rounded border-slate-300 text-slate-900 focus:ring-slate-900"
              />
              <Sparkles className="w-3 h-3 text-indigo-600" />
              <span>Agent Secondary Fallback</span>
            </label>
            <label
              className="inline-flex items-center gap-1.5 cursor-pointer text-amber-800 bg-amber-50 border border-amber-200 rounded px-2 py-0.5"
              title="Injects a fabricated 4.75% surcharge claim to demonstrate live hallucination detection"
            >
              <input
                type="checkbox"
                checked={injectProbe}
                onChange={(e) => setInjectProbe(e.target.checked)}
                className="rounded border-amber-400 text-amber-700 focus:ring-amber-600"
              />
              <Beaker className="w-3 h-3" />
              <span>Simulate Hallucination</span>
            </label>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-center gap-2.5 text-sm text-red-800">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Results View */}
      {result && (
        <div className="space-y-5">
          <TrustGauge
            trust={result.trust}
            usedSecondary={result.used_secondary_source}
            latencyMs={result.total_latency_ms}
          />

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <div className="lg:col-span-7 space-y-5">
              {/* Synthesized Answer */}
              <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
                <div className="flex items-center justify-between mb-2.5">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Grounded Regulatory Answer
                  </h3>
                  <span className="text-[11px] font-mono text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
                    {result.generation_mode}
                  </span>
                </div>
                <p
                  className={`text-sm leading-relaxed whitespace-pre-line ${
                    result.trust.abstained
                      ? "text-red-800 bg-red-50/70 border border-red-200 rounded-lg p-3.5 font-medium"
                      : "text-slate-800"
                  }`}
                >
                  {result.answer}
                </p>
              </div>

              {result.trust.conflicts && result.trust.conflicts.length > 0 && (
                <div className="bg-amber-50/70 border border-amber-300 rounded-xl p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
                      <h3 className="text-sm font-semibold text-amber-950">
                        Cross-Citation &amp; Temporal Reconciliation Alert
                      </h3>
                    </div>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300">
                      {result.trust.conflicts.length} conflict(s)
                    </span>
                  </div>
                  <div className="space-y-3">
                    {result.trust.conflicts.map((cf) => (
                      <div
                        key={cf.conflict_id}
                        className="bg-white border border-amber-200 rounded-lg p-3.5 space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-mono text-amber-700">
                              {cf.conflict_id}
                            </span>
                            <span className="text-xs font-semibold text-slate-900">
                              {cf.metric}
                            </span>
                          </div>
                          <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                            {cf.conflict_type.replace("_", " ")} · {cf.severity}
                          </span>
                        </div>
                        <p className="text-xs text-slate-700 leading-relaxed">{cf.summary}</p>
                        <div className="flex flex-wrap gap-2 pt-1">
                          {cf.values_observed.map((v, i) => (
                            <div
                              key={`${v.claim_id}-${i}`}
                              className="text-[11px] bg-slate-50 border border-slate-200 rounded-md px-2.5 py-1.5"
                            >
                              <div className="font-mono font-semibold text-slate-900">
                                {v.value}{" "}
                                <span className="text-slate-500 font-normal">({v.claim_id})</span>
                              </div>
                              <div className="text-slate-600">{v.period}</div>
                              <div className="text-slate-400 truncate max-w-[260px]">
                                {v.doc_title}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <ClaimInspector
                claims={result.claims}
                selectedClaimId={selectedClaim?.claim_id ?? null}
                onSelectClaim={(c) => setSelectedClaim(c)}
              />

              <AgentTraceView steps={result.agent_trace} />
            </div>

            <div className="lg:col-span-5">
              <EvidencePanel chunks={result.retrieved_chunks} selectedClaim={selectedClaim} />
            </div>
          </div>
        </div>
      )}

      {!result && !loading && (
        <div className="bg-white border border-dashed border-slate-300 rounded-xl p-10 text-center space-y-2">
          <Shield className="w-8 h-8 text-slate-400 mx-auto" />
          <h3 className="text-sm font-semibold text-slate-700">
            Ready to Audit Financial Documents
          </h3>
          <p className="text-xs text-slate-500 max-w-lg mx-auto">
            Select a preset above or submit your own query to see hybrid Dense + BM25 retrieval,
            agentic secondary-source fallback, and claim-by-claim hallucination verification.
          </p>
        </div>
      )}
    </div>
  );
};
