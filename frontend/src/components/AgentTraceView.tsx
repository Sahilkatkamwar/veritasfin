import React, { useState } from "react";
import { ChevronDown, ChevronRight, Cpu, GitBranch } from "lucide-react";
import type { AgentStep } from "../types";

interface AgentTraceViewProps {
  steps: AgentStep[];
}

export const AgentTraceView: React.FC<AgentTraceViewProps> = ({ steps }) => {
  const [open, setOpen] = useState(true);

  const badgeStyle = (status: AgentStep["status"]) => {
    switch (status) {
      case "triggered_fallback":
        return "bg-indigo-50 text-indigo-800 border-indigo-200";
      case "abstained":
        return "bg-red-50 text-red-800 border-red-200";
      case "skipped":
        return "bg-slate-100 text-slate-600 border-slate-200";
      default:
        return "bg-emerald-50 text-emerald-800 border-emerald-200";
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full px-5 py-3 bg-slate-50/70 flex items-center justify-between text-left hover:bg-slate-100/60 transition-colors cursor-pointer"
      >
        <div className="flex items-center gap-2">
          <GitBranch className="w-4 h-4 text-slate-700" />
          <span className="text-sm font-semibold text-slate-900">
            Agent Execution &amp; Verification Trace
          </span>
          <span className="text-xs font-mono text-slate-500">({steps.length} steps)</span>
        </div>
        {open ? (
          <ChevronDown className="w-4 h-4 text-slate-500" />
        ) : (
          <ChevronRight className="w-4 h-4 text-slate-500" />
        )}
      </button>

      {open && (
        <div className="p-4 space-y-2.5">
          {steps.map((step) => (
            <div
              key={step.step_number}
              className="flex items-start gap-3 p-2.5 rounded-lg border border-slate-100 bg-slate-50/40"
            >
              <div className="w-6 h-6 rounded-full bg-slate-900 text-white text-xs font-mono flex items-center justify-center shrink-0 mt-0.5">
                {step.step_number}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">{step.action}</span>
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded border ${badgeStyle(
                        step.status
                      )}`}
                    >
                      {step.status.replace("_", " ")}
                    </span>
                    <span className="text-[11px] font-mono text-slate-500">
                      {step.latency_ms.toFixed(1)} ms
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 mt-0.5 text-[11px] font-mono text-slate-500">
                  <Cpu className="w-3 h-3" />
                  <span>{step.tool_name}</span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{step.detail}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
