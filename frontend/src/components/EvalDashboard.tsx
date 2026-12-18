import React, { useEffect, useState } from "react";
import { CheckCircle2, ShieldAlert, TrendingUp } from "lucide-react";
import type { EvalResponse } from "../types";

export const EvalDashboard: React.FC = () => {
  const [evalData, setEvalData] = useState<EvalResponse | null>(null);
  const [catFilter, setCatFilter] = useState("ALL");

  useEffect(() => {
    fetch("/api/eval")
      .then((r) => r.json())
      .then((d: EvalResponse) => setEvalData(d))
      .catch(() => {});
  }, []);

  if (!evalData || !evalData.available || !evalData.baseline || !evalData.verified_agentic) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
        Evaluation results not yet loaded. Run <code className="font-mono">scripts/run_eval.py</code>.
      </div>
    );
  }

  const base = evalData.baseline;
  const ver = evalData.verified_agentic;

  const kpis = [
    {
      label: "Overall Answer Accuracy",
      baseline: `${base.overall_accuracy_pct.toFixed(1)}%`,
      verified: `${ver.overall_accuracy_pct.toFixed(1)}%`,
      delta: `+${(ver.overall_accuracy_pct - base.overall_accuracy_pct).toFixed(1)} pts`,
    },
    {
      label: "Claim Faithfulness",
      baseline: `${base.faithfulness_pct.toFixed(1)}%`,
      verified: `${ver.faithfulness_pct.toFixed(1)}%`,
      delta: `+${(ver.faithfulness_pct - base.faithfulness_pct).toFixed(1)} pts`,
    },
    {
      label: "Hallucination Rate",
      baseline: `${base.hallucination_rate_pct.toFixed(1)}%`,
      verified: `${ver.hallucination_rate_pct.toFixed(1)}%`,
      delta: `${(ver.hallucination_rate_pct - base.hallucination_rate_pct).toFixed(1)} pts`,
      lowerBetter: true,
    },
    {
      label: "Unanswerable Abstention",
      baseline: `${base.abstention_accuracy_pct.toFixed(1)}%`,
      verified: `${ver.abstention_accuracy_pct.toFixed(1)}%`,
      delta: `+${(ver.abstention_accuracy_pct - base.abstention_accuracy_pct).toFixed(1)} pts`,
    },
  ];

  const cases = (evalData.cases || []).filter(
    (c) => catFilter === "ALL" || c.category === catFilter
  );

  return (
    <div className="space-y-5">
      {/* Header Summary */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Evaluation Benchmark: Baseline Naive RAG vs. Trust-Verified Agentic RAG
            </h2>
            <p className="text-xs text-slate-500">
              {evalData.total_cases} hand-crafted Q&amp;A pairs ({evalData.answerable_cases}{" "}
              answerable across RBI/SEBI/Secondary Feed + {evalData.unanswerable_cases}{" "}
              adversarial out-of-scope)
            </p>
          </div>
          <span className="text-xs font-mono px-2.5 py-1 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 whitespace-nowrap shrink-0">
            Mean Trust Score: {ver.mean_trust_score_answerable.toFixed(1)}%
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {kpis.map((k) => (
            <div
              key={k.label}
              className="p-4 rounded-lg border border-slate-200 bg-slate-50/50 space-y-2"
            >
              <div className="text-xs font-medium text-slate-500">{k.label}</div>
              <div className="flex items-baseline justify-between">
                <div className="flex items-baseline gap-2">
                  <span className="text-xs font-mono text-slate-400 line-through">{k.baseline}</span>
                  <span className="text-xl font-bold font-mono text-slate-900">{k.verified}</span>
                </div>
                <span className="text-[11px] font-mono font-semibold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 inline-flex items-center gap-0.5">
                  <TrendingUp className="w-3 h-3" />
                  {k.delta}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Category Comparison */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">
          Accuracy &amp; Faithfulness by Evaluation Category
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(evalData.by_category || []).map((row) => (
            <div key={row.category} className="p-3.5 rounded-lg border border-slate-200 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-900">{row.category}</span>
                <span className="text-[11px] font-mono text-slate-500">{row.count} cases</span>
              </div>
              <div className="space-y-1.5 text-xs">
                <div>
                  <div className="flex justify-between mb-0.5">
                    <span className="text-slate-500">Baseline Naive RAG Accuracy</span>
                    <span className="font-mono text-slate-600">{row.baseline_accuracy_pct}%</span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-slate-400 rounded-full"
                      style={{ width: `${row.baseline_accuracy_pct}%` }}
                    />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between mb-0.5">
                    <span className="text-slate-700 font-medium">VeritasFin Agentic Accuracy</span>
                    <span className="font-mono font-semibold text-emerald-700">
                      {row.verified_accuracy_pct}%
                    </span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-emerald-600 rounded-full"
                      style={{ width: `${row.verified_accuracy_pct}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Case-level Audit Table */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Per-Question Audit Log</h3>
          <div className="flex flex-wrap gap-1.5">
            {["ALL", ...(evalData.by_category || []).map((c) => c.category)].map((cat) => (
              <button
                key={cat}
                onClick={() => setCatFilter(cat)}
                className={`text-xs px-2.5 py-1 rounded border cursor-pointer ${
                  catFilter === cat
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-600 border-slate-200 hover:bg-slate-100"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2.5 px-4 font-medium">ID</th>
                <th className="py-2.5 px-4 font-medium">Question &amp; Expected Ground Truth</th>
                <th className="py-2.5 px-4 font-medium">Category</th>
                <th className="py-2.5 px-4 font-medium text-right">Baseline Acc</th>
                <th className="py-2.5 px-4 font-medium text-right">Verified Acc</th>
                <th className="py-2.5 px-4 font-medium text-right">Trust</th>
                <th className="py-2.5 px-4 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {cases.map((c) => (
                <tr key={c.case_id} className="hover:bg-slate-50/70 align-top">
                  <td className="py-3 px-4 font-mono text-slate-500 whitespace-nowrap">
                    {c.case_id}
                  </td>
                  <td className="py-3 px-4 max-w-md">
                    <div className="font-medium text-slate-900">{c.question}</div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      Expected: {c.expected_answer}
                    </div>
                  </td>
                  <td className="py-3 px-4 text-slate-600 whitespace-nowrap">{c.category}</td>
                  <td className="py-3 px-4 font-mono text-right text-slate-500">
                    {c.baseline_accuracy.toFixed(0)}%
                  </td>
                  <td className="py-3 px-4 font-mono text-right font-semibold text-slate-900">
                    {c.verified_accuracy.toFixed(0)}%
                  </td>
                  <td className="py-3 px-4 font-mono text-right text-slate-700">
                    {c.verified_trust_score.toFixed(0)}%
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    {c.verified_hallucinated ? (
                      <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200">
                        <ShieldAlert className="w-3 h-3" /> Flagged
                      </span>
                    ) : c.abstained ? (
                      <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                        <CheckCircle2 className="w-3 h-3 text-emerald-600" /> Safe Abstain
                      </span>
                    ) : c.used_secondary_fallback ? (
                      <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                        Agent Fallback
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                        <CheckCircle2 className="w-3 h-3" /> Verified
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
