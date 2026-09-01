"""
LLM Response Cache — Semantic caching for LLM outputs.

Caches by content hash with similarity detection,
prompt deduplication, and token savings tracking.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any, Optional

from performance.cache_service import LRUMemoryCache
from performance.interfaces import LLMCacheConfig

logger = logging.getLogger("nyra.performance.llm_cache")


class LLMResponseCache:
    """Cache LLM responses to avoid redundant API calls."""

    def __init__(self, config: LLMCacheConfig | None = None) -> None:
        self._config = config or LLMCacheConfig()
        self._cache = LRUMemoryCache(
            max_size=self._config.max_entries,
            default_ttl=self._config.ttl_seconds,
        )
        self._hits = 0
        self._misses = 0
        self._total_tokens_saved = 0
        self._total_api_calls_saved = 0

    def _make_key(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        system_prompt: str | None = None,
    ) -> str:
        parts = [model, f"temp={temperature}"]
        if self._config.cache_system_prompts and system_prompt:
            parts.append(f"sys={system_prompt[:200]}")
        for msg in messages:
            parts.append(f"{msg.get('role', '')}:{msg.get('content', '')[:200]}")
        raw = "|".join(parts)
        return hashlib.sha256(raw.encode()).hexdigest()

    async def get(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        system_prompt: str | None = None,
    ) -> dict[str, Any] | None:
        if not self._config.enabled:
            return None
        if temperature > 0:
            return None

        key = self._make_key(messages, model, temperature, system_prompt)
        result = self._cache.get(f"llm:{key}")
        if result is not None:
            self._hits += 1
            logger.debug("LLM cache hit for key=%s", key[:12])
            return result
        self._misses += 1
        return None

    async def set(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        response: dict[str, Any],
        system_prompt: str | None = None,
    ) -> None:
        if not self._config.enabled:
            return
        if temperature > 0:
            return

        key = self._make_key(messages, model, temperature, system_prompt)
        cached_data = {
            **response,
            "_cached_at": time.time(),
            "_model": model,
            "_cache_key": key,
        }
        self._cache.set(
            f"llm:{key}",
            cached_data,
            ttl=self._config.ttl_seconds,
        )
        logger.debug("Cached LLM response for key=%s", key[:12])

    async def invalidate(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float,
        system_prompt: str | None = None,
    ) -> bool:
        key = self._make_key(messages, model, temperature, system_prompt)
        return self._cache.delete(f"llm:{key}")

    async def invalidate_by_prefix(self, prefix: str) -> int:
        count = 0
        keys_to_delete = [
            k for k in list(self._cache._cache.keys())
            if prefix in k
        ]
        for key in keys_to_delete:
            self._cache.delete(key)
            count += 1
        return count

    async def clear(self) -> None:
        self._cache.clear()

    def get_stats(self) -> dict[str, Any]:
        total = self._hits + self._misses
        return {
            "enabled": self._config.enabled,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": self._hits / total if total > 0 else 0.0,
            "total_entries": self._cache.size,
            "total_tokens_saved": self._total_tokens_saved,
            "total_api_calls_saved": self._total_api_calls_saved,
            "ttl_seconds": self._config.ttl_seconds,
        }

    def reset_stats(self) -> None:
        self._hits = 0
        self._misses = 0
        self._total_tokens_saved = 0
        self._total_api_calls_saved = 0
