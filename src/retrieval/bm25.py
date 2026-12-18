"""From-scratch Okapi BM25 implementation tuned for financial & regulatory text."""

from __future__ import annotations

from collections import Counter
import math
import re

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with", "by",
    "at", "from", "as", "is", "are", "was", "were", "be", "been", "being", "that",
    "this", "these", "those", "it", "its", "shall", "may", "will", "would", "can",
    "such", "all", "any", "into", "under", "within", "through", "about", "what",
    "which", "who", "how", "when", "where", "does", "do", "did", "has", "have",
}

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[./%-][a-z0-9]+)*%?")


def tokenize_financial(text: str) -> list[str]:
    """Tokenize text while preserving percentages, circular IDs, and hyphenated terms."""
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        clean = raw.strip(".-/")
        if not clean or clean in STOPWORDS:
            continue
        if len(clean) == 1 and not clean.isdigit():
            continue
        tokens.append(clean)
        # Also index sub-parts of slash/hyphen identifiers (e.g. 'rbi/2026-27/327' or 'brsr-core')
        if "/" in clean or "-" in clean:
            for part in re.split(r"[/-]", clean):
                if len(part) >= 2 and part not in STOPWORDS:
                    tokens.append(part)
    return tokens


class BM25Index:
    """Raw Okapi BM25 retriever (k1=1.5, b=0.75) with matched-term reporting."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_freqs: list[Counter[str]] = []
        self.doc_lens: list[int] = []
        self.avg_dl: float = 0.0
        self.idf: dict[str, float] = {}
        self.n_docs: int = 0

    def fit(self, corpus: list[str]) -> None:
        self.doc_freqs = []
        self.doc_lens = []
        df: Counter[str] = Counter()

        for text in corpus:
            toks = tokenize_financial(text)
            tf = Counter(toks)
            self.doc_freqs.append(tf)
            self.doc_lens.append(len(toks))
            for term in tf:
                df[term] += 1

        self.n_docs = len(corpus)
        self.avg_dl = (sum(self.doc_lens) / self.n_docs) if self.n_docs else 1.0
        self.idf = {}
        for term, freq in df.items():
            # Robertson-Sparck Jones smoothed IDF
            self.idf[term] = math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))

    def score_all(self, query: str) -> tuple[list[float], list[list[str]]]:
        q_tokens = tokenize_financial(query)
        unique_q = list(dict.fromkeys(q_tokens))
        scores = [0.0] * self.n_docs
        matched_terms: list[list[str]] = [[] for _ in range(self.n_docs)]

        if not self.n_docs or not unique_q:
            return scores, matched_terms

        for idx in range(self.n_docs):
            tf_map = self.doc_freqs[idx]
            dl = self.doc_lens[idx] or 1
            norm = self.k1 * (1.0 - self.b + self.b * (dl / self.avg_dl))
            s = 0.0
            hits: list[str] = []
            for term in unique_q:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                idf = self.idf.get(term, 0.0)
                s += idf * (tf * (self.k1 + 1.0)) / (tf + norm)
                hits.append(term)
            scores[idx] = s
            matched_terms[idx] = hits

        return scores, matched_terms
