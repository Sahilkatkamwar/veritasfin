"""Persistent SQLite + NumPy vector & audit store (with PostgreSQL/pgvector schema parity)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional
import numpy as np

from src.models import ChunkRecord, DocumentRecord


class LocalVectorStore:
    """Embedded SQLite + NumPy store for zero-setup execution alongside sql/schema_pgvector.sql."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    issuer TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    circular_number TEXT,
                    published_date TEXT,
                    source_url TEXT,
                    file_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    page_count INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    doc_title TEXT NOT NULL,
                    issuer TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    circular_number TEXT,
                    chunk_index INTEGER NOT NULL,
                    page_number INTEGER NOT NULL,
                    section_heading TEXT NOT NULL,
                    content TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    source_url TEXT,
                    embedding BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS query_audit_log (
                    audit_id TEXT PRIMARY KEY,
                    query_text TEXT NOT NULL,
                    trust_score REAL NOT NULL,
                    hallucination_risk TEXT NOT NULL,
                    supported_claims INTEGER NOT NULL,
                    partial_claims INTEGER NOT NULL,
                    unsupported_claims INTEGER NOT NULL,
                    used_secondary_source INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM documents")

    def upsert_document_and_chunks(
        self,
        doc: DocumentRecord,
        chunks: list[ChunkRecord],
        embeddings: np.ndarray,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO documents
                (doc_id, title, issuer, doc_type, circular_number, published_date,
                 source_url, file_path, sha256, page_count, chunk_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.doc_id,
                    doc.title,
                    doc.issuer,
                    doc.doc_type,
                    doc.circular_number,
                    doc.published_date,
                    doc.source_url,
                    doc.file_path,
                    doc.sha256,
                    doc.page_count,
                    len(chunks),
                ),
            )
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc.doc_id,))
            for i, chunk in enumerate(chunks):
                vec_bytes = embeddings[i].astype(np.float32).tobytes()
                conn.execute(
                    """
                    INSERT INTO chunks
                    (chunk_id, doc_id, doc_title, issuer, doc_type, circular_number,
                     chunk_index, page_number, section_heading, content, token_count,
                     source_url, embedding)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk.chunk_id,
                        chunk.doc_id,
                        chunk.doc_title,
                        chunk.issuer,
                        chunk.doc_type,
                        chunk.circular_number,
                        chunk.chunk_index,
                        chunk.page_number,
                        chunk.section_heading,
                        chunk.content,
                        chunk.token_count,
                        chunk.source_url,
                        vec_bytes,
                    ),
                )

    def load_documents(self) -> list[DocumentRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY doc_type, title").fetchall()
        return [DocumentRecord(**dict(r)) for r in rows]

    def load_chunks_and_embeddings(self) -> tuple[list[ChunkRecord], np.ndarray]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, d.published_date AS doc_published_date
                FROM chunks c
                LEFT JOIN documents d ON c.doc_id = d.doc_id
                ORDER BY c.doc_id, c.chunk_index
                """
            ).fetchall()
        if not rows:
            return [], np.zeros((0, 1), dtype=np.float32)

        chunks: list[ChunkRecord] = []
        vecs: list[np.ndarray] = []
        for r in rows:
            d = dict(r)
            emb_blob = d.pop("embedding")
            d["published_date"] = d.pop("doc_published_date", None)
            chunks.append(ChunkRecord(**d))
            vecs.append(np.frombuffer(emb_blob, dtype=np.float32))
        return chunks, np.vstack(vecs)

    def log_audit(
        self,
        audit_id: str,
        query_text: str,
        trust_score: float,
        hallucination_risk: str,
        supported: int,
        partial: int,
        unsupported: int,
        used_secondary: bool,
        latency_ms: float,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO query_audit_log
                (audit_id, query_text, trust_score, hallucination_risk,
                 supported_claims, partial_claims, unsupported_claims,
                 used_secondary_source, latency_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    query_text,
                    trust_score,
                    hallucination_risk,
                    supported,
                    partial,
                    unsupported,
                    1 if used_secondary else 0,
                    latency_ms,
                ),
            )

    def get_recent_audits(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM query_audit_log ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
