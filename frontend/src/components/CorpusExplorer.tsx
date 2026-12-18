import React, { useEffect, useState } from "react";
import { ExternalLink, FileText, Search } from "lucide-react";
import type { ChunkRecord, DocumentRecord } from "../types";

export const CorpusExplorer: React.FC = () => {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentRecord | null>(null);
  const [chunks, setChunks] = useState<ChunkRecord[]>([]);
  const [chunkFilter, setChunkFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("ALL");

  useEffect(() => {
    fetch("/api/documents")
      .then((r) => r.json())
      .then((d) => {
        const list: DocumentRecord[] = d.documents || [];
        setDocs(list);
        if (list.length > 0) setSelectedDoc(list[0]);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedDoc) return;
    const params = new URLSearchParams({ limit: "50" });
    if (chunkFilter.trim()) params.set("q", chunkFilter.trim());
    fetch(`/api/documents/${encodeURIComponent(selectedDoc.doc_id)}/chunks?${params.toString()}`)
      .then((r) => r.json())
      .then((d) => setChunks(d.chunks || []))
      .catch(() => setChunks([]));
  }, [selectedDoc, chunkFilter]);

  const filteredDocs = docs.filter((d) => typeFilter === "ALL" || d.doc_type === typeFilter);

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-start">
      {/* Left: Document Catalog */}
      <div className="md:col-span-5 bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-200 bg-slate-50/70 space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Indexed Regulatory Corpus</h2>
            <span className="text-xs font-mono text-slate-500">{filteredDocs.length} documents</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {["ALL", "RBI Circular", "SEBI Disclosure", "Annual Report"].map((t) => (
              <button
                key={t}
                onClick={() => setTypeFilter(t)}
                className={`text-xs px-2.5 py-1 rounded-md border cursor-pointer transition-colors ${
                  typeFilter === t
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-white text-slate-600 border-slate-200 hover:bg-slate-100"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        <div className="divide-y divide-slate-100 max-h-[680px] overflow-y-auto">
          {filteredDocs.map((doc) => {
            const active = selectedDoc?.doc_id === doc.doc_id;
            return (
              <button
                key={doc.doc_id}
                onClick={() => setSelectedDoc(doc)}
                className={`w-full text-left p-4 transition-colors cursor-pointer ${
                  active ? "bg-blue-50/60 border-l-4 border-l-blue-700" : "hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                    {doc.doc_type}
                  </span>
                  <span className="text-[11px] font-mono text-slate-500">
                    {doc.page_count}p · {doc.chunk_count} chunks
                  </span>
                </div>
                <div className="text-xs font-semibold text-slate-900 leading-snug">
                  {doc.title}
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                  <span>{doc.issuer}</span>
                  {doc.circular_number && (
                    <span className="font-mono text-slate-600">{doc.circular_number}</span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: Chunk Inspector */}
      <div className="md:col-span-7 bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden">
        {selectedDoc ? (
          <>
            <div className="p-4 border-b border-slate-200 bg-slate-50/70 space-y-2.5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{selectedDoc.title}</h3>
                  <div className="flex flex-wrap items-center gap-3 mt-1 text-xs text-slate-500">
                    <span className="font-mono">SHA256: {selectedDoc.sha256.slice(0, 12)}</span>
                    {selectedDoc.published_date && <span>Date: {selectedDoc.published_date}</span>}
                    {selectedDoc.source_url && (
                      <a
                        href={selectedDoc.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-blue-700 hover:underline"
                      >
                        Official Source <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={chunkFilter}
                  onChange={(e) => setChunkFilter(e.target.value)}
                  placeholder="Filter chunks inside this document..."
                  className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              </div>
            </div>

            <div className="divide-y divide-slate-100 max-h-[640px] overflow-y-auto">
              {chunks.map((c) => (
                <div key={c.chunk_id} className="p-4 space-y-1.5">
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
                    <span>
                      {c.chunk_id} · Section: {c.section_heading}
                    </span>
                    <span>
                      p.{c.page_number} · {c.token_count} tok
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-line">
                    {c.content}
                  </p>
                </div>
              ))}
              {chunks.length === 0 && (
                <div className="p-8 text-center text-xs text-slate-500">
                  No chunks match your filter.
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="p-10 text-center text-xs text-slate-500">
            <FileText className="w-7 h-7 text-slate-400 mx-auto mb-2" />
            Select a document to inspect its parsed chunks.
          </div>
        )}
      </div>
    </div>
  );
};
