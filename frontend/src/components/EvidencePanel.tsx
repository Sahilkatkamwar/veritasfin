import React from "react";
import { BookOpen, ExternalLink, Sparkles } from "lucide-react";
import type { ClaimVerification, RetrievedChunk } from "../types";

interface EvidencePanelProps {
  chunks: RetrievedChunk[];
  selectedClaim: ClaimVerification | null;
}

export const EvidencePanel: React.FC<EvidencePanelProps> = ({ chunks, selectedClaim }) => {
  const highlightedChunkId = selectedClaim?.cited_chunk_id ?? null;

  const renderHighlightedContent = (content: string, quote?: string | null) => {
    if (!quote || quote.length < 18) {
      return <span>{content}</span>;
    }
    const cleanContent = content.replace(/\n+/g, " ");
    const prefix = quote.slice(0, Math.min(48, quote.length)).trim();
    const idx = cleanContent.toLowerCase().indexOf(prefix.toLowerCase());
    if (idx === -1) {
      return (
        <div>
          <div className="mb-2 p-2.5 rounded bg-emerald-50 border border-emerald-200 text-xs text-emerald-950">
            <span className="font-semibold uppercase tracking-wider text-[10px] text-emerald-700 block mb-0.5">
              Matched Evidence Span
            </span>
            “{quote}”
          </div>
          <span className="text-slate-600">{content}</span>
        </div>
      );
    }
    const end = Math.min(cleanContent.length, idx + quote.length);
    return (
      <span>
        {cleanContent.slice(0, idx)}
        <mark className="bg-emerald-100 text-emerald-950 px-1 py-0.5 rounded font-medium">
          {cleanContent.slice(idx, end)}
        </mark>
        {cleanContent.slice(end)}
      </span>
    );
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
      <div className="px-4 py-3.5 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-blue-700" />
          <h3 className="text-sm font-semibold text-slate-900">Source Evidence Inspector</h3>
        </div>
        <span className="text-xs font-mono text-slate-500">{chunks.length} chunks</span>
      </div>

      <div className="divide-y divide-slate-100 max-h-[760px] overflow-y-auto">
        {chunks.map((rc, index) => {
          const isMatch = highlightedChunkId === rc.chunk.chunk_id;
          return (
            <div
              key={rc.chunk.chunk_id}
              className={`p-4 transition-colors ${
                isMatch ? "bg-emerald-50/40 ring-1 ring-inset ring-emerald-300" : "hover:bg-slate-50/60"
              }`}
            >
              <div className="flex items-start justify-between gap-2 mb-1.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-mono font-semibold px-1.5 py-0.5 rounded bg-slate-900 text-white">
                    C{index + 1}
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    {rc.chunk.chunk_id}
                  </span>
                  {rc.chunk.is_secondary_source && (
                    <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                      <Sparkles className="w-2.5 h-2.5" /> Secondary Feed
                    </span>
                  )}
                </div>
                <span className="text-[11px] font-mono text-slate-500 shrink-0">
                  p.{rc.chunk.page_number}
                </span>
              </div>

              <div className="text-xs font-semibold text-slate-900 leading-snug mb-1">
                {rc.chunk.doc_title}
              </div>
              <div className="text-[11px] text-slate-500 mb-2 flex flex-wrap items-center gap-2">
                <span>Section: {rc.chunk.section_heading}</span>
                {rc.chunk.circular_number && (
                  <span className="font-mono bg-slate-100 px-1.5 py-0.5 rounded">
                    {rc.chunk.circular_number}
                  </span>
                )}
                {rc.chunk.source_url && (
                  <a
                    href={rc.chunk.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-0.5 text-blue-700 hover:underline"
                  >
                    Source <ExternalLink className="w-2.5 h-2.5" />
                  </a>
                )}
              </div>

              <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-line">
                {isMatch
                  ? renderHighlightedContent(rc.chunk.content, selectedClaim?.evidence_quote)
                  : rc.chunk.content}
              </p>

              <div className="mt-2.5 pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-slate-500">
                <span>
                  Dense: {rc.dense_score.toFixed(2)} · BM25: {rc.bm25_score.toFixed(2)} · RRF:{" "}
                  {rc.rrf_score.toFixed(4)}
                </span>
                {rc.matched_terms.length > 0 && (
                  <span className="text-slate-400 truncate max-w-[200px]">
                    Hits: {rc.matched_terms.slice(0, 4).join(", ")}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
