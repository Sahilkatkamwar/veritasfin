"""FastAPI application exposing query, corpus explorer, live ingestion, and eval endpoints."""

from __future__ import annotations

from contextlib import asynccontextmanager
import hashlib
import json
from pathlib import Path
import re
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.agent.orchestrator import FinancialTrustAgent
from src.config import settings
from src.models import QueryRequest, QueryResponse
from src.retrieval.hybrid_retriever import HybridRetriever

retriever = HybridRetriever()
agent = FinancialTrustAgent(retriever=retriever)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    retriever.build_from_manifest(force_rebuild=False)
    yield


app = FastAPI(
    title="VeritasFin — Financial Document RAG & Trust Verification API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "documents_indexed": len(retriever.documents),
        "chunks_indexed": len(retriever.chunks),
        "llm_provider": settings.llm_provider,
        "vector_backend": "postgresql+pgvector" if settings.database_url else "sqlite+numpy-hybrid",
    }


@app.post("/api/query", response_model=QueryResponse)
def query_rag(req: QueryRequest) -> QueryResponse:
    if not retriever.chunks:
        raise HTTPException(status_code=503, detail="Corpus index is empty.")
    return agent.run(req, log_audit=True)


@app.get("/api/documents")
def list_documents() -> dict:
    return {
        "documents": [d.model_dump() for d in retriever.documents],
        "total_chunks": len(retriever.chunks),
    }


@app.get("/api/documents/{doc_id}/chunks")
def get_document_chunks(doc_id: str, q: Optional[str] = None, limit: int = 40) -> dict:
    chunks = [c for c in retriever.chunks if c.doc_id == doc_id]
    if not chunks:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    if q:
        ql = q.lower()
        chunks = [c for c in chunks if ql in c.content.lower() or ql in c.section_heading.lower()]
    return {
        "doc_id": doc_id,
        "count": len(chunks),
        "chunks": [c.model_dump() for c in chunks[:limit]],
    }


@app.post("/api/ingest")
async def ingest_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    issuer: str = Form("Uploaded Financial Institution"),
    doc_type: str = Form("Annual Report"),
    circular_number: str = Form(""),
) -> dict:
    suffix = Path(file.filename or "upload.txt").suffix.lower()
    if suffix not in {".pdf", ".txt", ".md", ".html", ".htm"}:
        raise HTTPException(status_code=400, detail="Supported formats: PDF, TXT, MD, HTML.")

    raw_bytes = await file.read()
    if len(raw_bytes) < 50:
        raise HTTPException(status_code=400, detail="Uploaded file is empty or too short.")

    safe_stem = re.sub(r"[^a-z0-9_-]+", "_", Path(file.filename or "doc").stem.lower()).strip("_")
    doc_id = f"upload-{safe_stem[:28]}-{hashlib.sha256(raw_bytes).hexdigest()[:6]}"
    dest_dir = settings.raw_dir / "uploads"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{doc_id}{suffix}"
    dest_path.write_bytes(raw_bytes)

    doc = retriever.ingest_uploaded_file(
        doc_id=doc_id,
        title=title.strip() or (file.filename or doc_id),
        issuer=issuer.strip(),
        doc_type=doc_type.strip(),
        file_path=dest_path,
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        circular_number=circular_number.strip() or None,
    )
    return {"status": "indexed", "document": doc.model_dump()}


@app.get("/api/eval")
def get_eval_results() -> dict:
    if not settings.eval_results_path.exists():
        return {"available": False, "message": "Run scripts/run_eval.py to generate benchmark results."}
    return {"available": True, **json.loads(settings.eval_results_path.read_text(encoding="utf-8"))}


@app.get("/api/audits")
def get_audits(limit: int = 15) -> dict:
    return {"audits": retriever.store.get_recent_audits(limit=limit)}


# Serve built React frontend if present
FRONTEND_DIST = settings.root_dir / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
