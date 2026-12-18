"""Claim-level verification engine against retrieved financial evidence chunks."""

from __future__ import annotations

import re
from typing import Optional
from sklearn.feature_extraction.text import TfidfVectorizer

from src.models import ClaimVerification, RetrievedChunk
from src.retrieval.bm25 import STOPWORDS

SENTENCE_SPLIT_RE = re.compile(r"(?<=\]\.)\s+|(?<=[.!?])\s+(?=[A-Z0-9\"(\[])")
CITATION_TAG_RE = re.compile(r"\s*\[(?:C|S|REF-?)?(\d+)\]")
NUMBER_TOKEN_RE = re.compile(
    r"(?:rs\.?|inr|usd|\$)?\s*\d+(?:,\d{2,3})*(?:\.\d+)?\s*(?:%|percent|bps|basis\s+points|crore|crores|lakh|lakhs|million|billion|days|hours|minutes|months|years)?",
    re.I,
)
PURE_NUM_RE = re.compile(r"\d+(?:,\d{2,3})*(?:\.\d+)?")
NEGATION_WORDS = {"not", "no", "never", "neither", "nor", "prohibited", "cannot", "exempt", "without", "barred"}


def _content_tokens(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9]{2,}", text.lower())
    return {t for t in toks if t not in STOPWORDS}


def _bigrams(text: str) -> set[tuple[str, str]]:
    toks = [t for t in re.findall(r"[a-z0-9]{2,}", text.lower()) if t not in STOPWORDS]
    return set(zip(toks, toks[1:])) if len(toks) >= 2 else set()


def _extract_numbers(text: str) -> list[str]:
    """Extract meaningful numeric quantities/percentages/years, ignoring bare citation indices."""
    cleaned = CITATION_TAG_RE.sub("", text)
    nums: list[str] = []
    for m in PURE_NUM_RE.findall(cleaned):
        norm = m.replace(",", "")
        # Ignore tiny list ordinals like '1' at start if not paired with unit, keep all real figures
        nums.append(norm)
    return list(dict.fromkeys(nums))


def _tfidf_sim(a: str, b: str) -> float:
    try:
        mat = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform([a, b])
        return float((mat[0] @ mat[1].T).toarray()[0, 0])
    except ValueError:
        return 0.0


def decompose_claims(answer_text: str) -> list[tuple[str, Optional[int]]]:
    """Split an answer into atomic verifiable claims with optional inline [C#] reference."""
    text = answer_text.strip()
    if not text:
        return []

    raw_sentences: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Strip markdown bullet prefixes
        line = re.sub(r"^[-*•]\s+", "", line)
        line = re.sub(r"^\d+\.\s+", "", line)
        for sent in SENTENCE_SPLIT_RE.split(line):
            s = sent.strip()
            if len(s) >= 20:
                raw_sentences.append(s)

    claims: list[tuple[str, Optional[int]]] = []
    for sent in raw_sentences:
        # Skip pure meta/abstention preambles
        low = sent.lower()
        if low.startswith("note:") or low.startswith("disclaimer:") or low.startswith("sources:"):
            continue
        m = CITATION_TAG_RE.search(sent)
        cited_idx = int(m.group(1)) if m else None
        clean_sent = CITATION_TAG_RE.sub("", sent).strip()
        clean_sent = re.sub(r"\s{2,}", " ", clean_sent)
        if len(clean_sent) >= 18:
            claims.append((clean_sent, cited_idx))
    return claims


def _candidate_windows(chunk_text: str) -> list[str]:
    """Produce sentence-level and 2-sentence sliding windows from a chunk for fine-grained citation."""
    sents = [s.strip() for s in SENTENCE_SPLIT_RE.split(chunk_text.replace("\n", " ")) if len(s.strip()) >= 15]
    if not sents:
        return [chunk_text[:450]]
    windows = list(sents)
    for i in range(len(sents) - 1):
        windows.append(f"{sents[i]} {sents[i + 1]}")
    return windows


def verify_claims(
    answer_text: str,
    retrieved_chunks: list[RetrievedChunk],
) -> list[ClaimVerification]:
    """Verify every claim in answer_text against retrieved_chunks."""
    claims = decompose_claims(answer_text)
    if not claims:
        return []

    results: list[ClaimVerification] = []

    for idx, (claim_text, cited_idx) in enumerate(claims, start=1):
        claim_toks = _content_tokens(claim_text)
        claim_bigrams = _bigrams(claim_text)
        claim_nums = _extract_numbers(claim_text)
        claim_negs = claim_toks & NEGATION_WORDS

        best_score = -1.0
        best_entailment = 0.0
        best_num_fidelity = 1.0
        best_quote = ""
        best_rc: Optional[RetrievedChunk] = None
        best_neg_conflict = False
        best_missing_nums: list[str] = []

        # Map 1-based cited index if provided
        preferred_chunk_id = (
            retrieved_chunks[cited_idx - 1].chunk.chunk_id
            if cited_idx is not None and 1 <= cited_idx <= len(retrieved_chunks)
            else None
        )

        for rc in retrieved_chunks:
            chunk_nums = set(_extract_numbers(rc.chunk.content))
            windows = _candidate_windows(rc.chunk.content)
            for win in windows:
                win_toks = _content_tokens(win)
                if not claim_toks or not win_toks:
                    continue

                # 1. Token recall (how much of the claim is grounded in the window)
                tok_recall = len(claim_toks & win_toks) / len(claim_toks)
                # 2. Bigram overlap
                win_bigrams = _bigrams(win)
                bi_recall = (len(claim_bigrams & win_bigrams) / len(claim_bigrams)) if claim_bigrams else tok_recall
                # 3. TF-IDF cosine
                cos = _tfidf_sim(claim_text, win)

                entailment = 0.50 * tok_recall + 0.25 * bi_recall + 0.25 * cos

                # 4. Numeric & circular identifier fidelity
                missing_nums: list[str] = []
                if claim_nums:
                    win_nums = set(_extract_numbers(win)) | chunk_nums
                    matched_nums = [n for n in claim_nums if n in win_nums]
                    missing_nums = [n for n in claim_nums if n not in win_nums]
                    num_fidelity = len(matched_nums) / len(claim_nums)
                else:
                    num_fidelity = 1.0

                # 5. Negation conflict check
                win_negs = win_toks & NEGATION_WORDS
                neg_conflict = bool(claim_negs) != bool(win_negs) and tok_recall >= 0.40

                # Small tie-breaker if this is the explicitly cited chunk
                cite_bonus = 0.03 if rc.chunk.chunk_id == preferred_chunk_id else 0.0
                composite = entailment * (0.45 + 0.55 * num_fidelity) - (0.20 if neg_conflict else 0.0) + cite_bonus

                if composite > best_score:
                    best_score = composite
                    best_entailment = min(1.0, entailment)
                    best_num_fidelity = num_fidelity
                    best_quote = win[:420]
                    best_rc = rc
                    best_neg_conflict = neg_conflict
                    best_missing_nums = missing_nums

        issues: list[str] = []
        if best_rc is None:
            verdict = "UNSUPPORTED"
            confidence = 0.0
            issues.append("NO_RETRIEVED_EVIDENCE")
            explanation = "No retrieved passages were available to verify this claim."
        else:
            if best_missing_nums:
                issues.append(f"UNVERIFIED_NUMBERS({', '.join(best_missing_nums)})")
            if best_neg_conflict:
                issues.append("POLARITY_CONFLICT")
            if preferred_chunk_id and preferred_chunk_id != best_rc.chunk.chunk_id and best_entailment >= 0.45:
                issues.append("CITATION_INDEX_MISMATCH")

            # Strict decision rules for financial trustworthiness
            if best_neg_conflict or (claim_nums and best_num_fidelity < 0.5):
                verdict = "UNSUPPORTED"
                confidence = round(max(0.05, min(0.42, best_entailment * best_num_fidelity)), 3)
                explanation = (
                    f"Flagged: numeric/polarity mismatch against {best_rc.chunk.doc_title} "
                    f"(missing/unmatched figures: {', '.join(best_missing_nums) or 'polarity flip'})."
                )
            elif best_entailment >= 0.48 and best_num_fidelity >= 0.85:
                verdict = "SUPPORTED"
                confidence = round(min(0.99, 0.55 + 0.44 * best_entailment), 3)
                explanation = (
                    f"Verified against {best_rc.chunk.doc_title} (p.{best_rc.chunk.page_number}, "
                    f"entailment={best_entailment:.2f}, numeric_fidelity={best_num_fidelity:.2f})."
                )
            elif best_entailment >= 0.30 and best_num_fidelity >= 0.50:
                verdict = "PARTIALLY_SUPPORTED"
                confidence = round(min(0.75, 0.35 + 0.40 * best_entailment), 3)
                issues.append("PARTIAL_LEXICAL_COVERAGE")
                explanation = (
                    f"Partially grounded in {best_rc.chunk.doc_title} (p.{best_rc.chunk.page_number}); "
                    f"some qualifiers or figures require manual review."
                )
            else:
                verdict = "UNSUPPORTED"
                confidence = round(max(0.05, best_entailment * 0.7), 3)
                issues.append("INSUFFICIENT_ENTAILMENT")
                explanation = (
                    f"Flagged as potential hallucination: claim is not sufficiently entailed by "
                    f"retrieved evidence (best entailment={best_entailment:.2f})."
                )

        results.append(
            ClaimVerification(
                claim_id=f"CLM-{idx:02d}",
                claim_text=claim_text,
                verdict=verdict,
                confidence=confidence,
                entailment_score=round(best_entailment, 3),
                numeric_fidelity=round(best_num_fidelity, 3),
                cited_chunk_id=best_rc.chunk.chunk_id if best_rc else None,
                cited_doc_title=best_rc.chunk.doc_title if best_rc else None,
                cited_page=best_rc.chunk.page_number if best_rc else None,
                evidence_quote=best_quote or None,
                explanation=explanation,
                flagged_issues=issues,
            )
        )

    return results
