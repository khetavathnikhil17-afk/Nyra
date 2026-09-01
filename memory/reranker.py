"""
Memory Intelligence Layer — Reranker.

Applies cross-signal reranking after initial retrieval. Takes the
ranked list from the retriever and applies additional scoring:
- Memory type diversity (avoid all same type)
- Access frequency boosting (frequently accessed = more relevant)
- Deduplication of near-identical content
- Cross-signal interaction (e.g., high importance + high semantic = bonus)
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Set

from memory.interfaces import (
    MemoryRecord,
    MemoryType,
    RetrievalQuery,
    RelationshipState,
    UserPreferences,
)

logger = logging.getLogger("nyra.memory.reranker")


# ============================================================
# Reranker configuration
# ============================================================

# Bonuses for cross-signal interactions
CROSS_SIGNAL_BONUSES = {
    "high_importance_semantic": 0.10,  # High importance + high semantic
    "high_importance_recency": 0.08,   # High importance + recent
    "preference_semantic": 0.05,       # Preference match + semantic match
    "relationship_recency": 0.07,      # Relationship relevant + recent
}

# Diversity penalty for too many same-type memories
DIVERSITY_PENALTY = 0.15

# Minimum similarity to consider two memories as duplicates
DUPLICATE_SIMILARITY_THRESHOLD = 0.90

# Frequency boost: each previous access adds this much (up to cap)
FREQUENCY_BOOST_PER_ACCESS = 0.02
FREQUENCY_BOOST_MAX = 0.20


class MemoryReranker:
    """
    Post-retrieval reranker.

    Takes a list of already-scored memories and applies:
    1. Cross-signal interaction bonuses
    2. Memory type diversity enforcement
    3. Near-duplicate suppression
    4. Access frequency boosting
    """

    def __init__(
        self,
        cross_signal_bonuses: Optional[Dict[str, float]] = None,
        diversity_penalty: float = DIVERSITY_PENALTY,
        duplicate_threshold: float = DUPLICATE_SIMILARITY_THRESHOLD,
    ) -> None:
        self._bonuses = cross_signal_bonuses or CROSS_SIGNAL_BONUSES.copy()
        self._diversity_penalty = diversity_penalty
        self._duplicate_threshold = duplicate_threshold

    async def rerank(
        self,
        memories: List[MemoryRecord],
        query: RetrievalQuery,
        relationship: Optional[RelationshipState] = None,
        preferences: Optional[UserPreferences] = None,
    ) -> List[MemoryRecord]:
        """
        Rerank a list of scored memories.

        Args:
            memories: Pre-scored memories from retrieval.
            query: The original query for context.
            relationship: Relationship state for cross-signal scoring.
            preferences: User preferences for cross-signal scoring.

        Returns:
            Reranked list with adjusted scores.
        """
        if not memories:
            return []

        start = time.perf_counter()

        # 1. Apply cross-signal bonuses
        for mem in memories:
            bonus = self._cross_signal_bonus(mem, relationship, preferences)
            mem.retrieval_score = min(1.0, mem.retrieval_score + bonus)

        # 2. Suppress near-duplicates
        memories = self._suppress_duplicates(memories)

        # 3. Apply diversity penalty
        memories = self._apply_diversity(memories)

        # 4. Apply access frequency boosting
        for mem in memories:
            freq_boost = self._frequency_boost(mem)
            mem.retrieval_score = min(1.0, mem.retrieval_score + freq_boost)

        # Re-sort
        memories.sort(key=lambda m: m.retrieval_score, reverse=True)

        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(
            "Reranked %d memories in %.1fms", len(memories), elapsed,
        )

        return memories

    # ----------------------------------------------------------
    # Cross-signal bonuses
    # ----------------------------------------------------------

    def _cross_signal_bonus(
        self,
        memory: MemoryRecord,
        relationship: Optional[RelationshipState],
        preferences: Optional[UserPreferences],
    ) -> float:
        """Compute cross-signal interaction bonuses."""
        bonus = 0.0

        # High importance + high semantic (retrieval_score as proxy)
        if memory.importance >= 60 and memory.retrieval_score >= 0.7:
            bonus += self._bonuses.get("high_importance_semantic", 0.0)

        # High importance + recent
        if memory.importance >= 60 and memory.age_hours < 24:
            bonus += self._bonuses.get("high_importance_recency", 0.0)

        # Relationship relevant + recent
        if relationship and memory.memory_type == MemoryType.RELATIONSHIP:
            if memory.age_hours < 48:
                bonus += self._bonuses.get("relationship_recency", 0.0)

        # Preference match (check tags and type)
        if memory.memory_type == MemoryType.PREFERENCE:
            if memory.retrieval_score >= 0.5:
                bonus += self._bonuses.get("preference_semantic", 0.0)

        return bonus

    # ----------------------------------------------------------
    # Duplicate suppression
    # ----------------------------------------------------------

    def _suppress_duplicates(
        self, memories: List[MemoryRecord],
    ) -> List[MemoryRecord]:
        """
        Suppress near-duplicate memories by keeping the highest-scored one.
        Uses simple token overlap for duplicate detection.
        """
        if len(memories) <= 1:
            return memories

        keep: List[MemoryRecord] = []
        seen_ids: Set[str] = set()

        for mem in memories:
            if mem.id in seen_ids:
                continue

            # Check against kept memories for near-duplicate
            is_duplicate = False
            for kept in keep:
                sim = self._token_overlap(mem.content, kept.content)
                if sim >= self._duplicate_threshold:
                    is_duplicate = True
                    break

            if not is_duplicate:
                keep.append(mem)
                seen_ids.add(mem.id)

        return keep

    @staticmethod
    def _token_overlap(text_a: str, text_b: str) -> float:
        """Compute token overlap similarity between two texts."""
        import re
        stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                "been", "being", "have", "has", "had", "do", "does", "did",
                "will", "would", "could", "should", "may", "might", "can",
                "shall", "to", "of", "in", "for", "on", "with", "at", "by",
                "from", "as", "into", "about", "it", "its", "this", "that",
                "and", "or", "but", "not", "no", "so", "if", "my", "your",
                "our", "their", "me", "him", "her", "us", "them", "you"}

        tokens_a = set(re.findall(r"[a-z0-9]+", text_a.lower())) - stop
        tokens_b = set(re.findall(r"[a-z0-9]+", text_b.lower())) - stop

        if not tokens_a or not tokens_b:
            return 0.0

        intersection = tokens_a & tokens_b
        union = tokens_a | tokens_b
        return len(intersection) / len(union) if union else 0.0

    # ----------------------------------------------------------
    # Diversity enforcement
    # ----------------------------------------------------------

    def _apply_diversity(
        self, memories: List[MemoryRecord],
    ) -> List[MemoryRecord]:
        """
        Apply diversity penalty to avoid too many same-type memories.
        Keeps the highest-scored memory of each type at full score,
        applies penalty to additional memories of the same type.
        """
        type_counts: Dict[MemoryType, int] = {}

        for mem in memories:
            current_count = type_counts.get(mem.memory_type, 0)
            if current_count > 0:
                # Apply progressive penalty
                penalty = self._diversity_penalty * min(current_count, 3)
                mem.retrieval_score = max(
                    0.0, mem.retrieval_score - penalty,
                )
            type_counts[mem.memory_type] = current_count + 1

        return memories

    # ----------------------------------------------------------
    # Frequency boosting
    # ----------------------------------------------------------

    def _frequency_boost(self, memory: MemoryRecord) -> float:
        """
        Boost memories that have been accessed frequently.
        This surfaces memories the user has found useful before.
        """
        boost = memory.access_count * FREQUENCY_BOOST_PER_ACCESS
        return min(boost, FREQUENCY_BOOST_MAX)
