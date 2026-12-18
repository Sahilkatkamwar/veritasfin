"""Application configuration for VeritasFin RAG & Trust Verification Engine."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    root_dir: Path = Path(__file__).resolve().parent.parent
    data_dir: Path = root_dir / "data"
    raw_dir: Path = data_dir / "raw"
    manifest_path: Path = data_dir / "corpus_manifest.json"
    secondary_feed_path: Path = data_dir / "secondary_feed.json"
    db_path: Path = data_dir / "finrag.db"
    eval_dataset_path: Path = root_dir / "eval" / "eval_dataset.json"
    eval_results_path: Path = root_dir / "eval" / "eval_results.json"

    # Chunking parameters
    chunk_size_chars: int = 1100
    chunk_overlap_chars: int = 180
    min_chunk_chars: int = 120

    # Retrieval & Agent thresholds
    top_k_retrieve: int = 6
    rrf_k: int = 60
    dense_weight: float = 0.55
    bm25_weight: float = 0.45
    agent_confidence_threshold: float = 0.45
    abstain_trust_threshold: float = 42.0

    # Optional external LLM settings
    llm_provider: str = os.environ.get("LLM_PROVIDER", "local").lower()
    llm_model: str = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    openai_api_key: str = os.environ.get("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.environ.get("ANTHROPIC_API_KEY", "")
    openrouter_api_key: str = os.environ.get("OPENROUTER_API_KEY", "")
    ollama_base_url: str = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    database_url: str = os.environ.get("DATABASE_URL", "")


settings = Settings()
