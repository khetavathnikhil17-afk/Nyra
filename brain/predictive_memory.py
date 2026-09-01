"""
Predictive Memory — Prefetches relevant memories based on predictions.

Anticipates which memories will be needed and preloads them,
improving response quality and reducing latency.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from brain.exceptions import MemoryRetrievalError
from brain.interfaces import (
    MemoryItem,
    Prediction,
    PredictionType,
)

logger = logging.getLogger("nyra.brain.predictive_memory")


@dataclass
class MemoryPrefetchRequest:
    """Request for memory prefetching."""

    user_id: str = ""
    prediction_id: str = ""
    search_terms: List[str] = field(default_factory=list)
    confidence: float = 0.0
    priority: float = 0.0
    created_at: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PrefetchedMemory:
    """A prefetched memory with relevance score."""

    memory: MemoryItem = field(default_factory=MemoryItem)
    relevance_score: float = 0.0
    prefetch_reason: str = ""
    prediction_id: str = ""
    prefetched_at: float = 0.0


class MemoryStore(Protocol):
    """Protocol for memory store interaction."""

    async def search(self, query: str, user_id: str, limit: int = 10) -> List[Dict[str, Any]]: ...


class PredictiveMemory:
    """
    Prefetches relevant memories based on predictions.

    Anticipates which memories will be needed and preloads them,
    improving response quality and reducing latency.
    """

    def __init__(
        self,
        memory_store: Optional[MemoryStore] = None,
        max_prefetch_per_prediction: int = 5,
        prefetch_confidence_threshold: float = 0.6,
        cache_ttl_minutes: int = 30,
    ) -> None:
        """
        Initialize the PredictiveMemory system.

        Args:
            memory_store: Memory store for retrieving memories
            max_prefetch_per_prediction: Maximum memories to prefetch per prediction
            prefetch_confidence_threshold: Minimum confidence to trigger prefetch
            cache_ttl_minutes: How long to cache prefetched memories
        """
        self._memory_store = memory_store
        self._max_prefetch_per_prediction = max_prefetch_per_prediction
        self._prefetch_confidence_threshold = prefetch_confidence_threshold
        self._cache_ttl_seconds = cache_ttl_minutes * 60

        self._prefetch_cache: Dict[str, List[PrefetchedMemory]] = {}
        self._prefetch_history: Dict[str, List[MemoryPrefetchRequest]] = {}
        self._stats = {
            "total_prefetches": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "memories_prefetched": 0,
        }

        logger.info(
            "PredictiveMemory initialized (max_per_prediction=%d, threshold=%.2f, cache_ttl=%dm)",
            max_prefetch_per_prediction,
            prefetch_confidence_threshold,
            cache_ttl_minutes,
        )

    async def prefetch_for_predictions(
        self,
        user_id: str,
        predictions: List[Prediction],
    ) -> List[PrefetchedMemory]:
        """
        Prefetch memories based on active predictions.

        Args:
            user_id: The user identifier
            predictions: Active predictions to prefetch for

        Returns:
            List of prefetched memories
        """
        all_prefetched: List[PrefetchedMemory] = []

        for prediction in predictions:
            if prediction.confidence < self._prefetch_confidence_threshold:
                continue

            # Generate search terms from prediction
            search_terms = self._extract_search_terms(prediction)
            if not search_terms:
                continue

            # Check cache first
            cache_key = f"{user_id}_{prediction.prediction_id}"
            cached = self._get_from_cache(cache_key)
            if cached:
                all_prefetched.extend(cached)
                self._stats["cache_hits"] += 1
                continue

            # Prefetch memories
            prefetched = await self._prefetch_memories(
                user_id, prediction, search_terms
            )
            all_prefetched.extend(prefetched)

            # Cache results
            if prefetched:
                self._cache_result(cache_key, prefetched)
                self._stats["cache_misses"] += 1

        self._stats["total_prefetches"] += 1
        self._stats["memories_prefetched"] += len(all_prefetched)

        return all_prefetched

    def _extract_search_terms(self, prediction: Prediction) -> List[str]:
        """Extract search terms from a prediction."""
        terms: List[str] = []

        # Extract from title
        if prediction.title:
            words = prediction.title.lower().split()
            # Filter common words
            stop_words = {"the", "a", "an", "is", "are", "was", "were", "will", "be"}
            terms.extend(w for w in words if w not in stop_words and len(w) > 2)

        # Extract from description
        if prediction.description:
            words = prediction.description.lower().split()
            stop_words = {"the", "a", "an", "is", "are", "was", "were", "will", "be"}
            terms.extend(w for w in words if w not in stop_words and len(w) > 2)

        # Extract from metadata
        if prediction.metadata:
            for key in ["topic", "mood", "goal_title", "need"]:
                if key in prediction.metadata:
                    value = prediction.metadata[key]
                    if isinstance(value, str):
                        terms.extend(value.lower().split())

        # Deduplicate and limit
        unique_terms = list(dict.fromkeys(terms))
        return unique_terms[:10]

    async def _prefetch_memories(
        self,
        user_id: str,
        prediction: Prediction,
        search_terms: List[str],
    ) -> List[PrefetchedMemory]:
        """Prefetch memories for a prediction."""
        prefetched: List[PrefetchedMemory] = []

        if not self._memory_store:
            logger.warning("No memory store configured for prefetching")
            return prefetched

        # Build search query
        query = " ".join(search_terms[:5])  # Limit query length

        try:
            # Search for relevant memories
            results = await self._memory_store.search(
                query=query,
                user_id=user_id,
                limit=self._max_prefetch_per_prediction,
            )

            current_time = time.time()

            for i, result in enumerate(results):
                # Convert dict to MemoryItem
                memory = MemoryItem(
                    id=result.get("id", ""),
                    content=result.get("content", ""),
                    category=result.get("category", "general"),
                    importance=result.get("importance", 0.5),
                    created_at=result.get("created_at", ""),
                    metadata=result.get("metadata", {}),
                )

                # Calculate relevance score
                relevance = self._calculate_relevance(
                    memory, search_terms, prediction
                )

                prefetched_memory = PrefetchedMemory(
                    memory=memory,
                    relevance_score=relevance,
                    prefetch_reason=f"Predicted need for: {prediction.title}",
                    prediction_id=prediction.prediction_id,
                    prefetched_at=current_time,
                )
                prefetched.append(prefetched_memory)

        except Exception as e:
            logger.error("Memory prefetch failed for prediction %s: %s",
                        prediction.prediction_id, e)

        return prefetched

    def _calculate_relevance(
        self,
        memory: MemoryItem,
        search_terms: List[str],
        prediction: Prediction,
    ) -> float:
        """Calculate relevance score for a prefetched memory."""
        score = 0.0

        # Content matching
        content_lower = memory.content.lower()
        matches = sum(1 for term in search_terms if term in content_lower)
        if search_terms:
            score += (matches / len(search_terms)) * 0.4

        # Importance score
        score += memory.importance * 0.3

        # Recency bonus
        try:
            created = float(memory.created_at) if memory.created_at else 0
            if created > 0:
                age_hours = (time.time() - created) / 3600
                recency_bonus = max(0, 0.3 - (age_hours / 1000))
                score += recency_bonus
        except (ValueError, TypeError):
            pass

        # Category matching with prediction type
        if prediction.prediction_type == PredictionType.EMOTION_FORECAST.value:
            if memory.category in ["emotional", "mood", "feelings"]:
                score += 0.2
        elif prediction.prediction_type == PredictionType.GOAL_OUTCOME.value:
            if memory.category in ["goals", "achievements", "progress"]:
                score += 0.2

        return min(1.0, score)

    def _get_from_cache(self, cache_key: str) -> Optional[List[PrefetchedMemory]]:
        """Get prefetched memories from cache."""
        if cache_key not in self._prefetch_cache:
            return None

        cached = self._prefetch_cache[cache_key]
        if not cached:
            return None

        # Check TTL
        oldest = min(m.prefetched_at for m in cached)
        if time.time() - oldest > self._cache_ttl_seconds:
            del self._prefetch_cache[cache_key]
            return None

        return cached

    def _cache_result(
        self,
        cache_key: str,
        prefetched: List[PrefetchedMemory],
    ) -> None:
        """Cache prefetched memories."""
        self._prefetch_cache[cache_key] = prefetched

    async def get_cached_memories(
        self,
        user_id: str,
        prediction_id: Optional[str] = None,
    ) -> List[PrefetchedMemory]:
        """Get cached prefetched memories."""
        results = []
        for key, memories in self._prefetch_cache.items():
            if key.startswith(user_id):
                if prediction_id is None or any(
                    m.prediction_id == prediction_id for m in memories
                ):
                    results.extend(memories)
        return results

    async def clear_cache(
        self,
        user_id: Optional[str] = None,
    ) -> int:
        """Clear prefetch cache."""
        if user_id:
            keys_to_remove = [
                k for k in self._prefetch_cache.keys()
                if k.startswith(user_id)
            ]
            for key in keys_to_remove:
                del self._prefetch_cache[key]
            return len(keys_to_remove)
        else:
            count = len(self._prefetch_cache)
            self._prefetch_cache.clear()
            return count

    async def invalidate_prediction(self, prediction_id: str) -> int:
        """Invalidate cache entries for a prediction."""
        keys_to_remove = [
            k for k, v in self._prefetch_cache.items()
            if any(m.prediction_id == prediction_id for m in v)
        ]
        for key in keys_to_remove:
            del self._prefetch_cache[key]
        return len(keys_to_remove)

    def get_stats(self) -> Dict[str, Any]:
        """Get predictive memory statistics."""
        return {
            **self._stats,
            "cache_size": len(self._prefetch_cache),
            "cached_items": sum(
                len(v) for v in self._prefetch_cache.values()
            ),
        }