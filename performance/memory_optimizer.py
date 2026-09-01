"""
Memory Retrieval Optimizer — Efficient memory search and retrieval.

Provides batch retrieval, relevance scoring cache,
result prefetching, and memory index for fast lookups.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from performance.cache_service import LRUMemoryCache

logger = logging.getLogger("nyra.performance.memory_optimizer")


class MemoryIndex:
    """Inverted index for fast memory lookups."""

    def __init__(self) -> None:
        self._word_to_memories: dict[str, set[str]] = {}
        self._memory_words: dict[str, set[str]] = {}

    def add(self, memory_id: str, text: str) -> None:
        words = set(_tokenize(text))
        self._memory_words[memory_id] = words
        for word in words:
            self._word_to_memories.setdefault(word, set()).add(memory_id)

    def remove(self, memory_id: str) -> None:
        words = self._memory_words.pop(memory_id, set())
        for word in words:
            self._word_to_memories.get(word, set()).discard(memory_id)

    def search(self, query: str, limit: int = 50) -> list[tuple[str, float]]:
        query_words = set(_tokenize(query))
        if not query_words:
            return []

        scores: dict[str, float] = {}
        for word in query_words:
            for mem_id in self._word_to_memories.get(word, set()):
                scores[mem_id] = scores.get(mem_id, 0) + 1.0

        scored = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return scored[:limit]

    @property
    def index_size(self) -> int:
        return len(self._word_to_memories)

    @property
    def document_count(self) -> int:
        return len(self._memory_words)


class MemoryRetrievalOptimizer:
    """Optimize memory retrieval with caching and batching."""

    def __init__(
        self,
        *,
        cache_ttl: int = 120,
        max_cache_entries: int = 5000,
        batch_size: int = 20,
    ) -> None:
        self._index = MemoryIndex()
        self._relevance_cache = LRUMemoryCache(
            max_size=max_cache_entries,
            default_ttl=cache_ttl,
        )
        self._result_cache = LRUMemoryCache(
            max_size=max_cache_entries,
            default_ttl=cache_ttl,
        )
        self._batch_size = batch_size
        self._prefetch_cache = LRUMemoryCache(max_size=1000, default_ttl=60)
        self._stats = {
            "searches": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "index_queries": 0,
            "batch_retrievals": 0,
        }

    def index_memory(self, memory_id: str, text: str, metadata: dict[str, Any] | None = None) -> None:
        self._index.add(memory_id, text)
        if metadata:
            self._index.add(memory_id, str(metadata))

    def remove_memory(self, memory_id: str) -> None:
        self._index.remove(memory_id)

    async def search(
        self,
        query: str,
        *,
        user_id: str | None = None,
        memory_type: str | None = None,
        limit: int = 20,
        min_relevance: float = 0.0,
    ) -> list[dict[str, Any]]:
        self._stats["searches"] += 1
        cache_key = f"search:{query}:{user_id}:{memory_type}:{limit}"
        cached = self._result_cache.get(cache_key)
        if cached is not None:
            self._stats["cache_hits"] += 1
            return cached
        self._stats["cache_misses"] += 1

        self._stats["index_queries"] += 1
        candidates = self._index.search(query, limit=limit * 3)

        results = []
        for mem_id, score in candidates:
            if score < min_relevance:
                continue
            results.append({
                "memory_id": mem_id,
                "relevance_score": score,
            })
            if len(results) >= limit:
                break

        self._result_cache.set(cache_key, results)
        return results

    async def batch_retrieve(
        self,
        queries: list[str],
        *,
        user_id: str | None = None,
        limit_per_query: int = 10,
    ) -> dict[str, list[dict[str, Any]]]:
        self._stats["batch_retrievals"] += 1
        results = {}
        for query in queries:
            results[query] = await self.search(
                query,
                user_id=user_id,
                limit=limit_per_query,
            )
        return results

    async def prefetch(
        self,
        user_id: str,
        recent_queries: list[str],
    ) -> None:
        for query in recent_queries[:5]:
            cache_key = f"prefetch:{user_id}:{query}"
            existing = self._prefetch_cache.get(cache_key)
            if existing is None:
                results = await self.search(query, user_id=user_id, limit=10)
                self._prefetch_cache.set(cache_key, results, ttl=60)

    async def invalidate_user(self, user_id: str) -> int:
        count = 0
        keys_to_delete = [
            k for k in list(self._result_cache._cache.keys())
            if user_id in k
        ]
        for key in keys_to_delete:
            self._result_cache.delete(key)
            count += 1
        return count

    def get_stats(self) -> dict[str, Any]:
        return {
            **self._stats,
            "index_size": self._index.index_size,
            "indexed_documents": self._index.document_count,
            "relevance_cache_size": self._relevance_cache.size,
            "result_cache_size": self._result_cache.size,
        }

    def reset_stats(self) -> None:
        for key in self._stats:
            self._stats[key] = 0


def _tokenize(text: str) -> list[str]:
    import re
    text = text.lower()
    words = re.findall(r"[a-z0-9]+", text)
    return [w for w in words if len(w) > 1]
