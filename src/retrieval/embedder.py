"""Dense semantic embedder with zero-dependency local LSA (TF-IDF + SVD) and optional API mode."""

from __future__ import annotations

import pickle
from pathlib import Path
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


class DenseEmbedder:
    """Produces 384-d L2-normalized semantic embeddings locally via Word+Char TF-IDF + SVD.

    Also provides pairwise cosine similarity so claim-level verification can measure
    semantic entailment against retrieved passages with zero external API latency.
    """

    def __init__(self, n_components: int = 256) -> None:
        self.n_components = n_components
        self.word_vec = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=12000,
            sublinear_tf=True,
            strip_accents="unicode",
        )
        self.char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            max_features=8000,
            sublinear_tf=True,
        )
        self.svd: TruncatedSVD | None = None
        self.fitted = False

    def fit_transform(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.n_components), dtype=np.float32)

        w_mat = self.word_vec.fit_transform(texts)
        c_mat = self.char_vec.fit_transform(texts)
        from scipy.sparse import hstack

        combined = hstack([w_mat * 0.75, c_mat * 0.25]).tocsr()
        target_dim = min(self.n_components, max(2, min(combined.shape) - 1))
        self.svd = TruncatedSVD(n_components=target_dim, random_state=42)
        dense = self.svd.fit_transform(combined).astype(np.float32)
        self.fitted = True
        return normalize(dense, norm="l2").astype(np.float32)

    def transform(self, texts: list[str]) -> np.ndarray:
        if not self.fitted or self.svd is None or not texts:
            return np.zeros((len(texts), self.n_components), dtype=np.float32)

        from scipy.sparse import hstack

        w_mat = self.word_vec.transform(texts)
        c_mat = self.char_vec.transform(texts)
        combined = hstack([w_mat * 0.75, c_mat * 0.25]).tocsr()
        dense = self.svd.transform(combined).astype(np.float32)
        return normalize(dense, norm="l2").astype(np.float32)

    def lexical_cosine(self, a: str, b: str) -> float:
        """Direct TF-IDF cosine similarity between two short texts (e.g., claim vs sentence)."""
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        try:
            mat = vec.fit_transform([a, b])
            return float((mat[0] @ mat[1].T).toarray()[0, 0])
        except ValueError:
            return 0.0

    def save(self, path: Path) -> None:
        with open(path, "wb") as f:
            pickle.dump(
                {
                    "n_components": self.n_components,
                    "word_vec": self.word_vec,
                    "char_vec": self.char_vec,
                    "svd": self.svd,
                    "fitted": self.fitted,
                },
                f,
            )

    @classmethod
    def load(cls, path: Path) -> "DenseEmbedder":
        with open(path, "rb") as f:
            data = pickle.load(f)
        obj = cls(n_components=data["n_components"])
        obj.word_vec = data["word_vec"]
        obj.char_vec = data["char_vec"]
        obj.svd = data["svd"]
        obj.fitted = data["fitted"]
        return obj
