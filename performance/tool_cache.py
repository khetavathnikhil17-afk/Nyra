"""
Tool Result Cache — Cache tool execution results.

Caches by tool name + arguments with TTL and invalidation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any, Optional

from performance.cache_service import LRUMemoryCache

logger = logging.getLogger("nyra.performance.tool_cache")


class ToolResultCache:
    """Cache tool results to avoid redundant executions."""

    def __init__(
        self,
        *,
        default_ttl: int = 300,
        max_entries: int = 5000,
    ) -> None:
        self._cache = LRUMemoryCache(max_size=max_entries, default_ttl=default_ttl)
        self._default_ttl = default_ttl
        self._hits = 0
        self._misses = 0
        self._tool_stats: dict[str, dict[str, int]] = {}

    def _make_key(self, tool_name: str, arguments: dict[str, Any]) -> str:
        try:
            args_str = json.dumps(arguments, sort_keys=True, default=str)
        except Exception:
            args_str = str(arguments)
        args_hash = hashlib.sha256(args_str.encode()).hexdigest()[:16]
        return f"tool:{tool_name}:{args_hash}"

    async def get(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> Any | None:
        key = self._make_key(tool_name, arguments)
        result = self._cache.get(key)
        if result is not None:
            self._hits += 1
            self._tool_stats.setdefault(tool_name, {"hits": 0, "misses": 0})
            self._tool_stats[tool_name]["hits"] += 1
            return result
        self._misses += 1
        self._tool_stats.setdefault(tool_name, {"hits": 0, "misses": 0})
        self._tool_stats[tool_name]["misses"] += 1
        return None

    async def set(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        result: Any,
        ttl: int | None = None,
    ) -> None:
        key = self._make_key(tool_name, arguments)
        self._cache.set(
            key,
            {
                "result": result,
                "_tool": tool_name,
                "_cached_at": time.time(),
            },
            ttl=ttl or self._default_ttl,
        )

    async def invalidate(self, tool_name: str, arguments: dict[str, Any]) -> bool:
        key = self._make_key(tool_name, arguments)
        return self._cache.delete(key)

    async def invalidate_tool(self, tool_name: str) -> int:
        count = 0
        keys_to_delete = [
            k for k in list(self._cache._cache.keys())
            if k.startswith(f"tool:{tool_name}:")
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
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": self._hits / total if total > 0 else 0.0,
            "total_entries": self._cache.size,
            "per_tool": dict(self._tool_stats),
        }

    def reset_stats(self) -> None:
        self._hits = 0
        self._misses = 0
        self._tool_stats.clear()
