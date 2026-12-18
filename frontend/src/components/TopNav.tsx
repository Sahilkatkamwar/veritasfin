import React from "react";
import { ShieldCheck, FileText, BarChart3, Upload, Database } from "lucide-react";
import type { HealthInfo } from "../types";

export type ActiveTab = "query" | "corpus" | "eval" | "ingest";

interface TopNavProps {
  activeTab: ActiveTab;
  setActiveTab: (tab: ActiveTab) => void;
  health: HealthInfo | null;
}

export const TopNav: React.FC<TopNavProps> = ({ activeTab, setActiveTab, health }) => {
  const navItems: { id: ActiveTab; label: string; icon: React.ReactNode }[] = [
    { id: "query", label: "Audit & Query", icon: <ShieldCheck className="w-4 h-4" /> },
    { id: "corpus", label: "Corpus Explorer", icon: <FileText className="w-4 h-4" /> },
    { id: "eval", label: "Eval Benchmark", icon: <BarChart3 className="w-4 h-4" /> },
    { id: "ingest", label: "Ingest Document", icon: <Upload className="w-4 h-4" /> },
  ];

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-slate-900 text-white flex items-center justify-center shadow-sm">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-900 tracking-tight text-base">
                VeritasFin
              </span>
              <span className="text-[11px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
                Trust-Layer RAG
              </span>
            </div>
            <p className="text-xs text-slate-500 hidden sm:block">
              Regulated Financial Document Intelligence &amp; Claim Verification
            </p>
          </div>
        </div>

        <nav className="flex items-center gap-1 bg-slate-100/80 p-1 rounded-lg border border-slate-200/80 shrink-0">
          {navItems.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs sm:text-sm font-medium whitespace-nowrap transition-all cursor-pointer ${
                  active
                    ? "bg-white text-slate-900 shadow-xs border border-slate-200/70"
                    : "text-slate-600 hover:text-slate-900 hover:bg-white/60"
                }`}
              >
                {item.icon}
                <span className="hidden md:inline">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="hidden md:flex items-center gap-2 text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-full px-3 py-1.5 whitespace-nowrap shrink-0">
          <Database className="w-3.5 h-3.5 text-blue-700" />
          {health ? (
            <span className="font-mono">
              {health.documents_indexed} docs · {health.chunks_indexed} chunks
            </span>
          ) : (
            <span className="font-mono text-slate-400">Connecting...</span>
          )}
          <span className="w-2 h-2 rounded-full bg-emerald-500" title="Backend healthy" />
        </div>
      </div>
    </header>
  );
};
