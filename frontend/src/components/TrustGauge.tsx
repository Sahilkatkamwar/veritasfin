import React from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import type { TrustBreakdown } from "../types";

interface TrustGaugeProps {
  trust: TrustBreakdown;
  usedSecondary: boolean;
  latencyMs: number;
}

export const TrustGauge: React.FC<TrustGaugeProps> = ({ trust, usedSecondary, latencyMs }) => {
  const score = Math.round(trust.trust_score);
  const radius = 38;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (score / 100) * circumference;

  const hasConflicts = (trust.conflicts?.length ?? 0) > 0;
  const riskConfig = {
    LOW: {
      stroke: "#059669",
      badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
      icon: <ShieldCheck className="w-4 h-4 text-emerald-600" />,
      label: "LOW RISK · VERIFIED",
    },
    MEDIUM: {
      stroke: "#D97706",
      badge: "bg-amber-50 text-amber-800 border-amber-200",
      icon: <AlertTriangle className="w-4 h-4 text-amber-600" />,
      label: hasConflicts
        ? "MEDIUM RISK · TEMPORAL / SOURCE CONFLICT"
        : "MEDIUM RISK · REVIEW FLAGGED CLAIMS",
    },
    HIGH: {
      stroke: "#DC2626",
      badge: "bg-red-50 text-red-800 border-red-200",
      icon: <ShieldAlert className="w-4 h-4 text-red-600" />,
      label: "HIGH HALLUCINATION RISK",
    },
    ABSTAINED: {
      stroke: "#DC2626",
      badge: "bg-red-50 text-red-800 border-red-200",
      icon: <ShieldAlert className="w-4 h-4 text-red-600" />,
      label: "TRUST GATE ABSTAINED",
    },
  }[trust.hallucination_risk];

  const metrics = [
    { label: "Faithfulness", value: trust.faithfulness_score },
    { label: "Citation Coverage", value: trust.citation_coverage },
    { label: "Numeric Fidelity", value: trust.numeric_fidelity },
    { label: "Cross-Source Cons.", value: trust.cross_source_consistency ?? 100 },
  ];

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-5">
        <div className="flex items-center gap-4">
          <div className="relative w-24 h-24 shrink-0 flex items-center justify-center">
            <svg className="w-24 h-24 -rotate-90" viewBox="0 0 96 96">
              <circle
                cx="48"
                cy="48"
                r={radius}
                fill="none"
                stroke="#E2E8F0"
                strokeWidth="7"
              />
              <circle
                cx="48"
                cy="48"
                r={radius}
                fill="none"
                stroke={riskConfig.stroke}
                strokeWidth="7"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
                className="transition-all duration-500"
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-xl font-bold font-mono text-slate-900">{score}%</span>
              <span className="text-[10px] uppercase tracking-wider text-slate-500 font-medium">
                Trust
              </span>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold border ${riskConfig.badge}`}
              >
                {riskConfig.icon}
                {riskConfig.label}
              </span>
              {usedSecondary && (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-indigo-50 text-indigo-800 border border-indigo-200">
                  Agent Secondary Fallback Used
                </span>
              )}
              <span className="text-xs font-mono text-slate-500">{latencyMs.toFixed(0)} ms</span>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600 pt-0.5">
              <span className="inline-flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                <strong className="font-mono text-slate-900">{trust.supported_count}</strong> Supported
              </span>
              <span className="inline-flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                <strong className="font-mono text-slate-900">{trust.partial_count}</strong> Partial
              </span>
              <span className="inline-flex items-center gap-1">
                <ShieldAlert className="w-3.5 h-3.5 text-red-600" />
                <strong className="font-mono text-slate-900">{trust.unsupported_count}</strong> Flagged
              </span>
              {hasConflicts && (
                <span className="inline-flex items-center gap-1 text-amber-800">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                  <strong className="font-mono">{trust.conflicts.length}</strong> Conflict(s)
                </span>
              )}
            </div>

            {trust.abstain_reason && (
              <p className="text-xs text-red-700 bg-red-50/80 border border-red-200 rounded-md px-2.5 py-1.5 mt-1 max-w-2xl">
                {trust.abstain_reason}
              </p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-2 gap-x-8 gap-y-3 min-w-[300px]">
          {metrics.map((m) => (
            <div key={m.label}>
              <div className="flex items-center justify-between gap-4 text-xs mb-1">
                <span className="text-slate-500 whitespace-nowrap">{m.label}</span>
                <span className="font-mono font-semibold text-slate-800 whitespace-nowrap">
                  {m.value.toFixed(0)}%
                </span>
              </div>
              <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    m.value >= 75
                      ? "bg-emerald-600"
                      : m.value >= 50
                        ? "bg-amber-500"
                        : "bg-red-500"
                  }`}
                  style={{ width: `${Math.min(100, Math.max(0, m.value))}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
