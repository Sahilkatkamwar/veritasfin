import React, { useState } from "react";
import { CheckCircle2, FileUp, AlertCircle } from "lucide-react";

interface IngestPanelProps {
  onIngested: () => void;
}

export const IngestPanel: React.FC<IngestPanelProps> = ({ onIngested }) => {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [issuer, setIssuer] = useState("Corporate Filing / Regulator");
  const [docType, setDocType] = useState("Annual Report");
  const [circularNumber, setCircularNumber] = useState("");
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setStatusMsg(null);
    setErrorMsg(null);

    try {
      const form = new FormData();
      form.append("file", file);
      form.append("title", title.trim() || file.name);
      form.append("issuer", issuer.trim());
      form.append("doc_type", docType);
      form.append("circular_number", circularNumber.trim());

      const resp = await fetch("/api/ingest", { method: "POST", body: form });
      if (!resp.ok) {
        throw new Error(await resp.text());
      }
      const data = await resp.json();
      setStatusMsg(
        `Indexed "${data.document.title}" (${data.document.page_count} page(s), ${data.document.chunk_count} chunk(s)) into hybrid vector + BM25 index.`
      );
      setFile(null);
      setTitle("");
      setCircularNumber("");
      onIngested();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto bg-white border border-slate-200 rounded-xl p-6 shadow-xs space-y-5">
      <div>
        <h2 className="text-base font-semibold text-slate-900">
          Ingest Additional Financial Document
        </h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Upload a PDF, TXT, Markdown, or HTML filing. VeritasFin parses pages, preserves section
          headings, and re-indexes both dense LSA vectors and Okapi BM25 live.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Document File (.pdf, .txt, .md, .html)
          </label>
          <input
            type="file"
            accept=".pdf,.txt,.md,.html,.htm"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              setFile(f);
              if (f && !title) setTitle(f.name.replace(/\.[^.]+$/, ""));
            }}
            className="block w-full text-xs text-slate-600 file:mr-3 file:py-2 file:px-3.5 file:rounded-md file:border file:border-slate-300 file:text-xs file:font-medium file:bg-slate-50 file:text-slate-700 hover:file:bg-slate-100"
            required
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Document Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., HDFC Bank Annual Report FY25"
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-700/20"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Issuer</label>
            <input
              type="text"
              value={issuer}
              onChange={(e) => setIssuer(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-700/20"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-blue-700/20"
            >
              <option value="Annual Report">Annual Report</option>
              <option value="RBI Circular">RBI Circular</option>
              <option value="SEBI Disclosure">SEBI Disclosure</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Circular / Filing ID (optional)
            </label>
            <input
              type="text"
              value={circularNumber}
              onChange={(e) => setCircularNumber(e.target.value)}
              placeholder="e.g., SEBI/HO/..."
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-700/20"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading || !file}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-medium cursor-pointer"
        >
          <FileUp className="w-4 h-4" />
          {loading ? "Parsing & Indexing..." : "Parse & Index Document"}
        </button>
      </form>

      {statusMsg && (
        <div className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}
    </div>
  );
};
