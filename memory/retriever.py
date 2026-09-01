"""
Memory Intelligence Layer — Hybrid Retriever.

Combines multiple retrieval signals to find the most relevant memories:
- Semantic similarity (TF-IDF cosine similarity)
- Recency (time since creation/access, exponential decay)
- Importance (scoring result from MemoryScorer)
- Relationship relevance (bond strength, shared context, inside jokes)
- Conversation context (current topic alignment)
- Preference alignment (matches user preferences)

When embeddings are available on MemoryRecord, uses cosine similarity.
Falls back to keyword-based scoring when embeddings are absent.
"""

from __future__ import annotations

import logging
import math
import time
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from memory.interfaces import (
    MemoryRecord,
    MemoryType,
    PreferenceCategory,
    RelationshipPhase,
    RetrievalQuery,
    RetrievalResult,
    RelationshipState,
    UserPreferences,
)

logger = logging.getLogger("nyra.memory.retriever")


# ============================================================
# Default weights for hybrid ranking
# ============================================================

DEFAULT_RANKING_WEIGHTS = {
    "semantic": 0.30,
    "recency": 0.15,
    "importance": 0.20,
    "relationship": 0.15,
    "context": 0.10,
    "preference": 0.10,
}


# ============================================================
# Hybrid Retriever
# ============================================================

class HybridRetriever:
    """
    Hybrid memory retriever combining multiple ranking signals.

    Supports two modes:
    1. Embedding-based: When MemoryRecord.embedding is populated,
       uses vector cosine similarity.
    2. Keyword fallback: When embeddings are absent, falls back to
       token overlap scoring with TF-IDF-like weighting.

    Additional ranking signals:
    - Temporal weighting (exponential decay on recency)
    - Relationship boosting (bond strength, shared experiences)
    - Preference alignment (matches known user preferences)
    - Conversation relevance (topic overlap with current context)
    """

    def __init__(
        self,
        ranking_weights: Optional[Dict[str, float]] = None,
        embedding_service: Optional[EmbeddingService] = None,
    ) -> None:
        self._weights = ranking_weights or DEFAULT_RANKING_WEIGHTS.copy()
        self._embedding_service = embedding_service
        self._normalize_weights()

    def _normalize_weights(self) -> None:
        total = sum(self._weights.values())
        if total > 0:
            self._weights = {k: v / total for k, v in self._weights.items()}

    async def retrieve(
        self,
        query: RetrievalQuery,
        candidate_memories: Optional[List[MemoryRecord]] = None,
        relationship: Optional[RelationshipState] = None,
        preferences: Optional[UserPreferences] = None,
    ) -> RetrievalResult:
        """
        Retrieve and rank memories for a query.

        Args:
            query: The retrieval query parameters.
            candidate_memories: Pre-filtered candidate memories.
                If None, an empty result is returned (the MemoryManager
                handles backend retrieval).
            relationship: Current relationship state for relevance boosting.
            preferences: User preferences for preference-aligned scoring.
        """
        start = time.perf_counter()
        candidates = candidate_memories or []

        # Apply filters
        filtered = self._apply_filters(candidates, query)

        if not filtered:
            elapsed = (time.perf_counter() - start) * 1000
            return RetrievalResult(
                memories=[],
                query=query.query,
                total_candidates=len(candidates),
                retrieval_latency_ms=elapsed,
                strategy_used="hybrid_cosine",
            )

        # Check if any candidates have embeddings
        has_embeddings = any(m.embedding is not None for m in filtered)

        if has_embeddings:
            ranked = self._rank_with_embeddings(
                filtered, query, relationship, preferences,
            )
        else:
            ranked = self._rank_with_keywords(
                filtered, query, relationship, preferences,
            )

        # Take top results
        result_memories = ranked[: query.max_results]

        elapsed = (time.perf_counter() - start) * 1000

        logger.debug(
            "Retrieved %d/%d memories in %.1fms (embeddings=%s)",
            len(result_memories), len(filtered), elapsed, has_embeddings,
        )

        return RetrievalResult(
            memories=result_memories,
            query=query.query,
            total_candidates=len(candidates),
            retrieval_latency_ms=elapsed,
            strategy_used="hybrid_cosine" if has_embeddings else "hybrid_keyword",
        )

    # ----------------------------------------------------------
    # Filtering
    # ----------------------------------------------------------

    def _apply_filters(
        self,
        memories: List[MemoryRecord],
        query: RetrievalQuery,
    ) -> List[MemoryRecord]:
        """Apply query filters to candidate memories."""
        result = []
        for mem in memories:
            # User filter
            if mem.user_id and mem.user_id != query.user_id:
                continue

            # Importance filter
            if mem.importance < query.min_importance:
                continue

            # Type filter
            if query.memory_types and mem.memory_type not in query.memory_types:
                continue

            # Tag filter
            if query.tags:
                if not any(t in mem.tags for t in query.tags):
                    continue

            result.append(mem)
        return result

    # ----------------------------------------------------------
    # Embedding-based ranking
    # ----------------------------------------------------------

    def _rank_with_embeddings(
        self,
        memories: List[MemoryRecord],
        query: RetrievalQuery,
        relationship: Optional[RelationshipState],
        preferences: Optional[UserPreferences],
    ) -> List[MemoryRecord]:
        """Rank memories using vector cosine similarity."""
        # Build query embedding from query text
        query_emb = self._get_query_embedding(query.query, memories)

        # Build candidate matrix
        valid_memories = []
        emb_list = []
        for mem in memories:
            if mem.embedding is not None:
                valid_memories.append(mem)
                emb_list.append(mem.embedding)

        if not emb_list:
            return self._rank_with_keywords(
                memories, query, relationship, preferences,
            )

        candidate_matrix = np.array(emb_list, dtype=np.float32)
        query_vec = np.array(query_emb, dtype=np.float32)

        # Vectorized cosine similarity
        q_norm = np.linalg.norm(query_vec)
        c_norms = np.linalg.norm(candidate_matrix, axis=1)
        c_norms = np.maximum(c_norms, 1e-10)

        cosine_sims = candidate_matrix @ query_vec / (c_norms * q_norm)
        cosine_sims = np.clip(cosine_sims, 0.0, 1.0).astype(np.float32)

        # Compute composite scores
        for i, mem in enumerate(valid_memories):
            semantic = float(cosine_sims[i])
            recency = self._recency_score(mem)
            importance = self._importance_score(mem)
            rel_score = self._relationship_score(mem, relationship)
            ctx_score = self._context_score(mem, query)
            pref_score = self._preference_score(mem, preferences)

            composite = (
                semantic * self._weights["semantic"]
                + recency * self._weights["recency"]
                + importance * self._weights["importance"]
                + rel_score * self._weights["relationship"]
                + ctx_score * self._weights["context"]
                + pref_score * self._weights["preference"]
            )
            mem.retrieval_score = max(0.0, min(1.0, composite))

        # Sort by composite score descending
        valid_memories.sort(key=lambda m: m.retrieval_score, reverse=True)
        return valid_memories

    def _get_query_embedding(
        self, query: str, memories: List[MemoryRecord],
    ) -> List[float]:
        """
        Get query embedding. Uses the embedding service if available,
        otherwise falls back to keyword hashing.
        """
        # Use embedding service if available
        if self._embedding_service is not None and self._embedding_service.is_fitted:
            return self._embedding_service.embed(query)

        # Find first memory with an embedding to determine dimension
        for mem in memories:
            if mem.embedding is not None:
                dim = len(mem.embedding)
                break
        else:
            return []

        # Build a simple TF-IDF-like query embedding using hashing trick
        return self._keyword_to_embedding(query, dim)

    def _keyword_to_embedding(
        self, text: str, dim: int,
    ) -> List[float]:
        """
        Convert text to a sparse embedding using hashing trick.
        This provides a deterministic embedding without needing a fitted
        vectorizer — works as a query-side fallback.
        """
        import re

        stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                "been", "being", "have", "has", "had", "do", "does", "did",
                "will", "would", "could", "should", "may", "might", "can",
                "shall", "to", "of", "in", "for", "on", "with", "at", "by",
                "from", "as", "into", "about", "it", "its", "this", "that",
                "and", "or", "but", "not", "no", "so", "if", "my", "your",
                "our", "their", "me", "him", "her", "us", "them", "you"}

        tokens = re.findall(r"[a-z0-9]+", text.lower())
        tokens = [t for t in tokens if t not in stop and len(t) > 1]

        vec = np.zeros(dim, dtype=np.float32)
        if not tokens:
            return vec.tolist()

        for token in tokens:
            # Hash token to a position in the vector
            h = hash(token) % dim
            vec[h] += 1.0

        # L2 normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm

        return vec.tolist()

    # ----------------------------------------------------------
    # Keyword-based ranking (fallback)
    # ----------------------------------------------------------

    def _rank_with_keywords(
        self,
        memories: List[MemoryRecord],
        query: RetrievalQuery,
        relationship: Optional[RelationshipState],
        preferences: Optional[UserPreferences],
    ) -> List[MemoryRecord]:
        """Rank memories using keyword overlap scoring."""
        for mem in memories:
            semantic = self._keyword_score(query.query, mem.content)
            recency = self._recency_score(mem)
            importance = self._importance_score(mem)
            rel_score = self._relationship_score(mem, relationship)
            ctx_score = self._context_score(mem, query)
            pref_score = self._preference_score(mem, preferences)

            composite = (
                semantic * self._weights["semantic"]
                + recency * self._weights["recency"]
                + importance * self._weights["importance"]
                + rel_score * self._weights["relationship"]
                + ctx_score * self._weights["context"]
                + pref_score * self._weights["preference"]
            )
            mem.retrieval_score = max(0.0, min(1.0, composite))

        memories.sort(key=lambda m: m.retrieval_score, reverse=True)
        return memories

    def _keyword_score(self, query: str, content: str) -> float:
        """
        Keyword-based semantic similarity using token overlap.
        Enhanced with IDF-like weighting for common vs rare terms.
        """
        if not query:
            return 0.0

        stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                "been", "being", "have", "has", "had", "do", "does", "did",
                "will", "would", "could", "should", "may", "might", "can",
                "shall", "to", "of", "in", "for", "on", "with", "at", "by",
                "from", "as", "into", "about", "it", "its", "this", "that",
                "and", "or", "but", "not", "no", "so", "if", "my", "your",
                "our", "their", "me", "him", "her", "us", "them", "you"}

        import re
        query_words = set(re.findall(r"[a-z0-9]+", query.lower())) - stop
        content_words = set(re.findall(r"[a-z0-9]+", content.lower())) - stop

        if not query_words:
            return 0.0

        overlap = query_words & content_words
        if not overlap:
            return 0.0

        # Jaccard base
        union = query_words | content_words
        jaccard = len(overlap) / len(union) if union else 0.0

        # Coverage: what fraction of query terms appear in content
        coverage = len(overlap) / len(query_words)

        # Exact phrase bonus
        phrase_bonus = 0.0
        if query.lower() in content.lower():
            phrase_bonus = 0.3

        return min(1.0, jaccard * 0.3 + coverage * 0.5 + phrase_bonus * 0.2)

    # ----------------------------------------------------------
    # Individual scoring signals
    # ----------------------------------------------------------

    def _recency_score(self, memory: MemoryRecord) -> float:
        """
        Score based on how recently the memory was created or accessed.
        Uses exponential decay: halves every 24 hours of non-access,
        with a slower decay for creation time.
        """
        now = time.time()
        hours_since_access = (now - memory.last_accessed) / 3600
        hours_since_create = (now - memory.created_at) / 3600

        # Access decay: half-life of 24 hours
        access_decay = math.exp(-hours_since_access / 24)
        # Creation decay: half-life of 1 week
        create_decay = math.exp(-hours_since_create / 168)

        return access_decay * 0.7 + create_decay * 0.3

    def _importance_score(self, memory: MemoryRecord) -> float:
        """Normalize importance to 0.0–1.0."""
        return min(1.0, memory.importance / 100.0)

    def _relationship_score(
        self,
        memory: MemoryRecord,
        relationship: Optional[RelationshipState],
    ) -> float:
        """Boost memories relevant to the relationship context."""
        if not relationship:
            return 0.0

        score = 0.0

        # Boost relationship-type memories when bond is strong
        if memory.memory_type == MemoryType.RELATIONSHIP:
            score += relationship.bond_strength * 0.5

        # Boost memories with shared experiences
        if "shared_experience" in memory.tags:
            score += min(1.0, relationship.shared_experiences / 20) * 0.3

        # Boost memories matching inside jokes
        if memory.id in [
            j.split(":")[0] for j in relationship.inside_jokes if ":" in j
        ]:
            score += 0.5

        # Boost memories from high-trust phases
        if relationship.phase in (
            RelationshipPhase.CLOSE_FRIEND,
            RelationshipPhase.INTIMATE,
            RelationshipPhase.DEEP_BOND,
        ):
            # Memories with emotional content get a boost in intimate phases
            if any(
                tag in memory.tags
                for tag in ("emotion", "personal", "intimate", "vulnerability")
            ):
                score += 0.2

        # Boost memories matching affection terms
        if memory.content:
            content_lower = memory.content.lower()
            for term in relationship.affection_terms_used:
                if term.lower() in content_lower:
                    score += 0.15
                    break

        return min(1.0, score)

    def _context_score(
        self,
        memory: MemoryRecord,
        query: RetrievalQuery,
    ) -> float:
        """Score based on conversation context alignment."""
        if not query.context_hint:
            return 0.0

        stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                "been", "being", "have", "has", "had", "do", "does", "did",
                "will", "would", "could", "should", "may", "might", "can",
                "shall", "to", "of", "in", "for", "on", "with", "at", "by",
                "from", "as", "into", "about", "it", "its", "this", "that",
                "and", "or", "but", "not", "no", "so", "if", "my", "your",
                "our", "their", "me", "him", "her", "us", "them", "you"}

        import re
        hint_words = set(re.findall(r"[a-z0-9]+", query.context_hint.lower())) - stop
        content_words = set(re.findall(r"[a-z0-9]+", memory.content.lower())) - stop

        if not hint_words:
            return 0.0

        overlap = hint_words & content_words
        return min(1.0, len(overlap) / len(hint_words))

    def _preference_score(
        self,
        memory: MemoryRecord,
        preferences: Optional[UserPreferences],
    ) -> float:
        """
        Boost memories that align with known user preferences.
        Checks if memory content matches any stored preferences.
        """
        if not preferences:
            return 0.0

        score = 0.0
        content_lower = memory.content.lower()

        for category, pref_values in preferences.preferences.items():
            if not pref_values:
                continue

            # Check confidence for this category
            confidence = preferences.get_confidence(category)
            if confidence < 0.3:
                continue

            # Check if any preference value appears in the memory
            for pref_val in pref_values:
                if pref_val.lower() in content_lower:
                    # Higher confidence = stronger boost
                    score += 0.15 * confidence
                    break

        # Preference memories get a direct boost
        if memory.memory_type == MemoryType.PREFERENCE:
            score += 0.2

        return min(1.0, score)
