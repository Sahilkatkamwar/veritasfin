# Stage 1: Build React + TypeScript + Tailwind frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Production Python FastAPI + Pre-indexed Hybrid RAG runtime
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    LLM_PROVIDER=local

# Create non-root user (required by Hugging Face Spaces and recommended for Render)
RUN useradd -m -u 1000 appuser
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/ ./data/
COPY eval/ ./eval/
COPY sql/ ./sql/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Pre-build SQLite + Dense LSA + BM25 index at build time for fast (<2s) container startup
RUN python -c "from src.retrieval.hybrid_retriever import HybridRetriever; HybridRetriever().build_from_manifest(force_rebuild=True)" \
    && chown -R appuser:appuser /app

USER appuser

# 7860 is the default Hugging Face Spaces port; Render injects $PORT automatically
EXPOSE 7860

CMD ["sh", "-c", "uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
