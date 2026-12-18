import React from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, ShieldAlert } from "lucide-react";
import type { ClaimVerification } from "../types";

interface ClaimInspectorProps {
  claims: ClaimVerification[];
  selectedClaimId: string | null;
  onSelectClaim: (claim: ClaimVerification) => void;
}

export const ClaimInspector: React.FC<ClaimInspectorProps> = ({
  claims,
  selectedClaimId,
  onSelectClaim,
}) => {
  if (!claims.length) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-5 text-sm text-slate-500">
        No factual claims were emitted (pipeline abstained prior to generation to prevent ungrounded output).
      </div>
    );
  }

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
      <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Claim-by-Claim Citation &amp; Hallucination Audit
          </h3>
          <p className="text-xs text-slate-500">
            Click any claim to inspect its verified source passage and numeric fidelity breakdown
          </p>
        </div>
        <span className="text-xs font-mono text-slate-500">{claims.length} claims</span>
      </div>

      <div className="divide-y divide-slate-100">
        {claims.map((claim) => {
          const isSelected = selectedClaimId === claim.claim_id;
          const style = {
            SUPPORTED: {
              badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
              border: "border-l-emerald-500",
              icon: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />,
              label: "VERIFIED",
            },
            PARTIALLY_SUPPORTED: {
              badge: "bg-amber-50 text-amber-800 border-amber-200",
              border: "border-l-amber-500",
              icon: <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />,
              label: "PARTIAL",
            },
            UNSUPPORTED: {
              badge: "bg-red-50 text-red-800 border-red-200",
              border: "border-l-red-500",
              icon: <ShieldAlert className="w-3.5 h-3.5 text-red-600" />,
              label: "FLAGGED",
            },
          }[claim.verdict];

          return (
            <button
              key={claim.claim_id}
              onClick={() => onSelectClaim(claim)}
              className={`w-full text-left p-4 border-l-4 transition-colors cursor-pointer ${
                style.border
              } ${isSelected ? "bg-blue-50/50" : "hover:bg-slate-50/80"}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-slate-400">{claim.claim_id}</span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold border ${style.badge}`}
                  >
                    {style.icon}
                    {style.label}
                  </span>
                  {claim.cited_chunk_id && (
                    <span className="text-[11px] font-mono text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded border border-blue-200/80 inline-flex items-center gap-1">
                      {claim.cited_chunk_id} · p.{claim.cited_page ?? 1}
                      <ExternalLink className="w-2.5 h-2.5" />
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3 text-[11px] font-mono text-slate-500">
                  <span>Entail: {(claim.entailment_score * 100).toFixed(0)}%</span>
                  <span>Num: {(claim.numeric_fidelity * 100).toFixed(0)}%</span>
                </div>
              </div>

              <p className="text-sm text-slate-800 leading-relaxed">{claim.claim_text}</p>

              <p className="text-xs text-slate-500 mt-1.5">{claim.explanation}</p>

              {claim.flagged_issues.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {claim.flagged_issues.map((issue) => (
                    <span
                      key={issue}
                      className="text-[11px] font-mono px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200"
                    >
                      {issue}
                    </span>
                  ))}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};
