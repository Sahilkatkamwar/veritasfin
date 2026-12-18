import React, { useCallback, useEffect, useState } from "react";
import type { HealthInfo } from "./types";
import { TopNav, type ActiveTab } from "./components/TopNav";
import { QueryWorkspace } from "./components/QueryWorkspace";
import { CorpusExplorer } from "./components/CorpusExplorer";
import { EvalDashboard } from "./components/EvalDashboard";
import { IngestPanel } from "./components/IngestPanel";

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("query");
  const [health, setHealth] = useState<HealthInfo | null>(null);

  const refreshHealth = useCallback(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then((d: HealthInfo) => setHealth(d))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <TopNav activeTab={activeTab} setActiveTab={setActiveTab} health={health} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {activeTab === "query" && <QueryWorkspace />}
        {activeTab === "corpus" && <CorpusExplorer />}
        {activeTab === "eval" && <EvalDashboard />}
        {activeTab === "ingest" && <IngestPanel onIngested={refreshHealth} />}
      </main>

      <footer className="border-t border-slate-200 bg-white py-3 px-6 text-xs text-slate-500">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>
            VeritasFin · Raw Hybrid RAG (Dense LSA + Okapi BM25 + RRF) with Claim &amp; Numeric
            Trust Layer
          </span>
          <span className="font-mono text-[11px]">
            Backend: {health?.vector_backend ?? "sqlite+numpy-hybrid"} · Provider:{" "}
            {health?.llm_provider ?? "local"}
          </span>
        </div>
      </footer>
    </div>
  );
}

export default App;
