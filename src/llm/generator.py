"""Grounded answer generation with external LLM support and local neural-extractive synthesis."""

from __future__ import annotations

import re
import httpx
from sklearn.feature_extraction.text import TfidfVectorizer

from src.config import settings
from src.models import RetrievedChunk
from src.retrieval.bm25 import tokenize_financial

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"₹])|(?<=:)\s+(?=\(?\d+\))")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?%?")
BOILERPLATE_RE = re.compile(
    r"^(?:contents\s+glossary|table\s+of\s+contents|circular\s+ho/|to,?\s+all\s+|sir\s*/\s*madam|dear\s+sir)",
    re.I,
)


def _clean_sentence(s: str) -> str:
    s = re.sub(r"\s+", " ", s.replace("\n", " ")).strip()
    # Strip stray leading footnote numbers (e.g. "6 It moderated..." -> "It moderated...")
    s = re.sub(r"^\d{1,2}\s+(?=[A-Z])", "", s)
    return s


def _split_candidates(chunk_text: str) -> list[str]:
    """Split chunk into readable sentences/clauses without dropping long regulatory lists."""
    flat = chunk_text.replace("\n", " ")
    raw_sents = SENTENCE_RE.split(flat)
    out: list[str] = []
    for raw in raw_sents:
        s = _clean_sentence(raw)
        if len(s) <= 580:
            out.append(s)
        else:
            # Split long enumerated regulatory clauses on semicolon or item markers rather than discarding
            parts = re.split(r";\s+|(?=\(\d+\)\s+)|(?=\([a-z]\)\s+)", s)
            buf = ""
            for p in parts:
                p = p.strip()
                if not p:
                    continue
                if len(buf) + len(p) + 2 <= 520:
                    buf = f"{buf}; {p}".strip("; ")
                else:
                    if buf:
                        out.append(buf)
                    buf = p[:560]
            if buf:
                out.append(buf)
    return out


def _score_sentences(query: str, chunks: list[RetrievedChunk]) -> list[tuple[float, int, str]]:
    """Rank individual sentences across retrieved chunks by query relevance + MMR diversity."""
    q_toks = set(tokenize_financial(query))
    q_has_num_intent = any(
        w in query.lower()
        for w in [
            "how much", "how many", "how long", "rate", "percent", "%", "bps", "crore", "lakh",
            "limit", "threshold", "when", "timeline", "timeframe", "date", "ratio", "total",
            "income", "surplus", "minimum", "net worth", "assets", "gnpa", "nnpa", "glide path",
            "growth", "share", "hours", "days",
        ]
    )

    candidates: list[tuple[int, str, float]] = []
    seen_norm: set[str] = set()
    for c_idx, rc in enumerate(chunks, start=1):
        for s in _split_candidates(rc.chunk.content):
            if len(s) < 30 or len(s) > 600:
                continue
            if not s[0].isupper() and not s[0].isdigit():
                continue
            if BOILERPLATE_RE.match(s) or s.count("..") >= 2 or s.count("|") >= 3:
                continue
            norm = re.sub(r"[^a-z0-9]", "", s.lower())[:90]
            if norm in seen_norm:
                continue
            seen_norm.add(norm)

            s_toks = set(tokenize_financial(s))
            if not s_toks:
                continue
            overlap = len(q_toks & s_toks) / max(1, len(q_toks))
            try:
                mat = TfidfVectorizer(ngram_range=(1, 2)).fit_transform([query, s])
                cos = float((mat[0] @ mat[1].T).toarray()[0, 0])
            except ValueError:
                cos = 0.0

            num_bonus = 0.14 if (q_has_num_intent and NUMBER_RE.search(s)) else 0.0
            # Penalize pure cross-reference stubs like "...as per the following table:"
            stub_penalty = -0.15 if s.endswith(":") else 0.0
            chunk_rank_bonus = 0.08 * (1.0 / c_idx)
            score = 0.45 * overlap + 0.37 * cos + num_bonus + chunk_rank_bonus + stub_penalty
            candidates.append((c_idx, s, score))

    candidates.sort(key=lambda x: x[2], reverse=True)

    # MMR selection for non-redundant multi-sentence answer
    selected: list[tuple[float, int, str]] = []
    for c_idx, s, rel in candidates:
        if len(selected) >= 5:
            break
        s_toks = set(tokenize_financial(s))
        redundant = False
        for _, _, prev in selected:
            p_toks = set(tokenize_financial(prev))
            jacc = len(s_toks & p_toks) / max(1, len(s_toks | p_toks))
            if jacc > 0.62:
                redundant = True
                break
        if not redundant and rel > 0.06:
            selected.append((rel, c_idx, s))

    return selected


def _call_external_llm(query: str, chunks: list[RetrievedChunk]) -> str | None:
    """Call configured external LLM provider if API key is present and valid."""
    provider = settings.llm_provider
    if provider == "local":
        return None

    context_blocks = []
    for idx, rc in enumerate(chunks, start=1):
        context_blocks.append(
            f"[C{idx}] ({rc.chunk.doc_title}, p.{rc.chunk.page_number}, Section: {rc.chunk.section_heading})\n"
            f"{rc.chunk.content}"
        )
    context_str = "\n\n".join(context_blocks)

    system_prompt = (
        "You are a regulated financial compliance assistant. Answer ONLY using the provided evidence chunks. "
        "Cite every factual sentence inline using [C1], [C2], etc. Never invent numbers, dates, or rules. "
        "If the evidence does not contain the answer, clearly state that the corpus does not specify it."
    )
    user_prompt = f"Question: {query}\n\nRetrieved Evidence:\n{context_str}\n\nConcise grounded answer (3-5 sentences):"

    try:
        if provider in {"openai", "openrouter"}:
            api_key = settings.openai_api_key if provider == "openai" else settings.openrouter_api_key
            if not api_key:
                return None
            base = "https://api.openai.com/v1" if provider == "openai" else "https://openrouter.ai/api/v1"
            resp = httpx.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 350,
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()

        if provider == "anthropic" and settings.anthropic_api_key:
            resp = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "max_tokens": 350,
                    "temperature": 0.1,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            return resp.json()["content"][0]["text"].strip()

        if provider == "ollama":
            resp = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.llm_model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"].strip()
    except Exception:
        return None

    return None


def generate_grounded_answer(
    query: str,
    chunks: list[RetrievedChunk],
    inject_unverified_claim_demo: bool = False,
) -> tuple[str, str]:
    """Generate a cited answer from retrieved chunks; returns (answer_text, mode)."""
    external = _call_external_llm(query, chunks)
    if external:
        answer = external
        mode = f"llm:{settings.llm_provider}/{settings.llm_model}"
    else:
        selected = _score_sentences(query, chunks)
        if not selected:
            answer = (
                "The retrieved regulatory and financial documents do not contain sufficiently specific "
                "passages to answer this question reliably."
            )
            return answer, "local-extractive"

        lines = []
        for _, c_idx, sent in selected:
            sent_clean = sent.rstrip(".")
            lines.append(f"{sent_clean} [C{c_idx}].")
        answer = " ".join(lines)
        mode = "local-grounded-synthesizer"

    if inject_unverified_claim_demo:
        # Deliberate hallucination stress-test so reviewers/interviewers can see the Trust Layer catch it
        answer += (
            " Additionally, regulated entities must maintain an emergency AI capital surcharge of 4.75% "
            "and submit weekly board attestations within 12 hours under Circular RBI/2026-27/999 [C1]."
        )
        mode += "+hallucination-probe"

    return answer, mode


def generate_naive_baseline_answer(query: str, chunks: list[RetrievedChunk]) -> str:
    """Naive baseline RAG generator (single top-chunk pass, no confidence gate, no abstention).

    Used in the evaluation harness to benchmark Vanilla RAG against Trust-Verified Agentic RAG.
    """
    if not chunks:
        return "Based on standard regulatory practice, entities must comply with applicable RBI and SEBI guidelines."
    # Naive baseline blindly grabs leading sentences from top-1 chunk regardless of retrieval confidence
    top_text = chunks[0].chunk.content.replace("\n", " ")
    sents = [s.strip() for s in SENTENCE_RE.split(top_text) if len(s.strip()) >= 25]
    if not sents:
        return top_text[:300]
    return " ".join(sents[:2])
