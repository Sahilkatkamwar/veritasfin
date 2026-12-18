"""FastAPI integration tests for health, query, corpus explorer, and eval endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient
from src.api.main import app


def test_api_end_to_end():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["documents_indexed"] >= 15
        assert h_json["chunks_indexed"] >= 500

        # Primary corpus query
        q1 = client.post(
            "/api/query",
            json={"query": "What were the revised LAF policy repo rate, SDF rate, and MSF rate on December 04, 2026?"},
        )
        assert q1.status_code == 200
        d1 = q1.json()
        assert d1["trust"]["abstained"] is False
        assert d1["trust"]["trust_score"] >= 80.0
        assert "6.00" in d1["answer"]

        # Hallucination probe test
        q2 = client.post(
            "/api/query",
            json={
                "query": "What were the revised LAF policy repo rate, SDF rate, and MSF rate on December 04, 2026?",
                "inject_unverified_claim_demo": True,
            },
        )
        assert q2.status_code == 200
        d2 = q2.json()
        assert d2["trust"]["unsupported_count"] >= 1
        assert d2["trust"]["trust_score"] < d1["trust"]["trust_score"]

        # Adversarial abstention test
        q3 = client.post(
            "/api/query",
            json={"query": "What was Tesla's Q3 2025 gross margin on Cybertruck battery packs?"},
        )
        assert q3.status_code == 200
        assert q3.json()["trust"]["abstained"] is True

        # Agent secondary fallback test
        q4 = client.post(
            "/api/query",
            json={"query": "What are the four NBFC layers under RBI Scale Based Regulation (SBR)?"},
        )
        assert q4.status_code == 200
        assert q4.json()["used_secondary_source"] is True

        # Corpus and Eval endpoints
        docs = client.get("/api/documents")
        assert docs.status_code == 200
        assert len(docs.json()["documents"]) >= 15

        ev = client.get("/api/eval")
        assert ev.status_code == 200
        assert ev.json()["available"] is True
