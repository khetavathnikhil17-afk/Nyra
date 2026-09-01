"""
Memory Intelligence Layer — Embedding Service.

Provides TF-IDF based text embeddings with cosine similarity.
Lightweight, no external API dependency — operates entirely in-memory.

The TF-IDF vectorizer learns a vocabulary from the corpus and produces
fixed-dimensional sparse vectors. Cosine similarity is computed via
numpy dot products for fast batch retrieval.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

logger = logging.getLogger("nyra.memory.embedding")


# ============================================================
# Text preprocessing
# ============================================================

_STOP_WORDS = frozenset({
    "i", "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "shall", "to", "of", "in", "for", "on",
    "with", "at", "by", "from", "as", "into", "about", "it", "its", "this",
    "that", "and", "or", "but", "not", "no", "so", "if", "my", "your",
    "our", "their", "me", "him", "her", "us", "them", "you", "he", "she",
    "we", "they", "am", "than", "then", "there", "here", "when", "where",
    "how", "what", "which", "who", "whom", "whose", "why", "all", "each",
    "every", "both", "few", "more", "most", "other", "some", "such", "only",
    "own", "same", "just", "also", "now", "very", "too", "much", "many",
    "well", "back", "even", "still", "already", "yet", "ever", "never",
})


def _tokenize(text: str) -> List[str]:
    """Lowercase, strip punctuation, remove stop words."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in _STOP_WORDS and len(t) > 1]


# ============================================================
# TF-IDF Vectorizer
# ============================================================

class TFIDFVectorizer:
    """
    Lightweight TF-IDF vectorizer.

    Learns vocabulary and IDF weights from a corpus, then maps
    any text to a fixed-dimensional vector.
    """

    def __init__(self, max_features: int = 2048) -> None:
        self._max_features = max_features
        self._vocab: Dict[str, int] = {}
        self._idf: Dict[str, float] = {}
        self._fitted = False

    @property
    def dimension(self) -> int:
        return len(self._vocab)

    def fit(self, corpus: Sequence[str]) -> None:
        """Learn vocabulary and IDF from a corpus of documents."""
        doc_freq: Counter[str] = Counter()
        term_freq: Counter[str] = Counter()
        n_docs = len(corpus)

        for doc in corpus:
            tokens = _tokenize(doc)
            unique = set(tokens)
            for t in unique:
                doc_freq[t] += 1
            for t in tokens:
                term_freq[t] += 1

        # Keep top features by frequency
        top_terms = term_freq.most_common(self._max_features)
        self._vocab = {term: idx for idx, (term, _) in enumerate(top_terms)}

        # Compute IDF: log((1 + n_docs) / (1 + df)) + 1  (smoothed)
        self._idf = {}
        for term in self._vocab:
            df = doc_freq.get(term, 0)
            self._idf[term] = math.log((1 + n_docs) / (1 + df)) + 1.0

        self._fitted = True
        logger.debug(
            "TFIDFVectorizer fitted: %d docs, %d features, dim=%d",
            n_docs, len(self._vocab), self.dimension,
        )

    def transform(self, text: str) -> np.ndarray:
        """Transform a single text to a TF-IDF vector."""
        if not self._fitted:
            raise RuntimeError("Vectorize must be fitted before transform")

        tokens = _tokenize(text)
        if not tokens:
            return np.zeros(self.dimension, dtype=np.float32)

        # Term frequency
        tf_counts = Counter(tokens)
        n_tokens = len(tokens)

        vec = np.zeros(self.dimension, dtype=np.float32)
        for term, count in tf_counts.items():
            if term in self._vocab:
                idx = self._vocab[term]
                tf = count / n_tokens
                vec[idx] = tf * self._idf.get(term, 1.0)

        # L2 normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm

        return vec

    def transform_batch(self, texts: Sequence[str]) -> np.ndarray:
        """Transform multiple texts to a matrix (n_texts, dim)."""
        return np.vstack([self.transform(t) for t in texts])

    def save_state(self) -> Dict[str, object]:
        """Serialize vectorizer state for persistence."""
        return {
            "max_features": self._max_features,
            "vocab": self._vocab,
            "idf": self._idf,
            "fitted": self._fitted,
        }

    def load_state(self, state: Dict[str, object]) -> None:
        """Restore vectorizer state from persistence."""
        self._max_features = int(state["max_features"])
        self._vocab = dict(state["vocab"])  # type: ignore[arg-type]
        self._idf = dict(state["idf"])  # type: ignore[arg-type]
        self._fitted = bool(state["fitted"])


# ============================================================
# Embedding Service
# ============================================================

class EmbeddingService:
    """
    High-level embedding service for the memory system.

    Maintains a TF-IDF vectorizer that adapts as memories are added.
    Provides cosine similarity computation for retrieval.
    """

    def __init__(self, max_features: int = 2048) -> None:
        self._vectorizer = TFIDFVectorizer(max_features=max_features)
        self._fitted = False
        # Cache of known embeddings (memory_id -> embedding)
        self._embedding_cache: Dict[str, np.ndarray] = {}

    @property
    def dimension(self) -> int:
        return self._vectorizer.dimension

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    def fit(self, corpus: Sequence[str]) -> None:
        """Fit the vectorizer on a corpus of memory contents."""
        if len(corpus) < 1:
            logger.debug("Empty corpus, skipping fit")
            return
        self._vectorizer.fit(corpus)
        self._fitted = True

    def embed(self, text: str) -> List[float]:
        """Embed a single text, returning a Python list."""
        if not self._fitted:
            # Auto-fit on first use
            self.fit([text])
        vec = self._vectorizer.transform(text)
        return vec.tolist()

    def embed_batch(self, texts: Sequence[str]) -> List[List[float]]:
        """Embed multiple texts."""
        if not self._fitted:
            self.fit(list(texts))
        matrix = self._vectorizer.transform_batch(texts)
        return matrix.tolist()

    def embed_and_cache(
        self, memory_id: str, text: str,
    ) -> List[float]:
        """Embed and cache for later batch similarity queries."""
        vec = self.embed(text)
        self._embedding_cache[memory_id] = np.array(vec, dtype=np.float32)
        return vec

    def cosine_similarity(
        self,
        query_embedding: List[float],
        candidate_embeddings: Dict[str, List[float]],
    ) -> Dict[str, float]:
        """
        Compute cosine similarity between a query and all candidates.

        Returns dict of {memory_id: similarity_score}.
        """
        if not candidate_embeddings:
            return {}

        q_vec = np.array(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm == 0:
            return {mid: 0.0 for mid in candidate_embeddings}

        results: Dict[str, float] = {}
        for mid, emb in candidate_embeddings.items():
            c_vec = np.array(emb, dtype=np.float32)
            c_norm = np.linalg.norm(c_vec)
            if c_norm == 0:
                results[mid] = 0.0
            else:
                sim = float(np.dot(q_vec, c_vec) / (q_norm * c_norm))
                results[mid] = max(0.0, min(1.0, sim))

        return results

    def cosine_similarity_batch(
        self,
        query_embedding: np.ndarray,
        candidate_matrix: np.ndarray,
    ) -> np.ndarray:
        """
        Vectorized cosine similarity for a query against many candidates.

        Args:
            query_embedding: (dim,) array
            candidate_matrix: (n_candidates, dim) array

        Returns:
            (n_candidates,) array of similarity scores
        """
        q_norm = np.linalg.norm(query_embedding)
        if q_norm == 0:
            return np.zeros(len(candidate_matrix), dtype=np.float32)

        c_norms = np.linalg.norm(candidate_matrix, axis=1)
        # Avoid division by zero
        c_norms = np.maximum(c_norms, 1e-10)

        sims = candidate_matrix @ query_embedding / (c_norms * q_norm)
        return np.clip(sims, 0.0, 1.0).astype(np.float32)

    def refit(self, corpus: Sequence[str]) -> None:
        """Re-fit the vectorizer with an updated corpus, preserving cache."""
        self._vectorizer.fit(corpus)
        self._fitted = True
        # Re-embed all cached items
        # (caller should re-populate cache after refit if needed)

    def save_state(self) -> Dict[str, object]:
        """Serialize full service state."""
        return {
            "vectorizer": self._vectorizer.save_state(),
            "fitted": self._fitted,
        }

    def load_state(self, state: Dict[str, object]) -> None:
        """Restore service state."""
        self._vectorizer.load_state(dict(state["vectorizer"]))  # type: ignore[arg-type]
        self._fitted = bool(state["fitted"])
