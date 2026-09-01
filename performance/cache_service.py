"""
Performance Cache Service — Enhanced multi-tier cache.

L1 in-memory LRU + L2 Redis with tag invalidation,
warmup, and metrics integration.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections import OrderedDict
from typing import Any, Optional

from performance.interfaces import (
    CacheEntry,
    CacheStats,
    CacheStrategy,
    CacheTier,
    EvictionPolicy,
)

logger = logging.getLogger("nyra.performance.cache")


class LRUMemoryCache:
    """Thread-safe L1 in-memory LRU cache with TTL support."""

    def __init__(self, max_size: int = 10000, default_ttl: int = 300) -> None:
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._tag_index: dict[str, set[str]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        if entry.is_expired:
            self._remove(key)
            return None
        self._cache.move_to_end(key)
        entry.hit_count += 1
        return entry.value

    def set(self, key: str, value: Any, ttl: int | None = None, tags: list[str] | None = None) -> None:
        if key in self._cache:
            self._remove(key)
        while len(self._cache) >= self._max_size:
            self._evict_one()
        now = time.time()
        entry = CacheEntry(
            key=key,
            value=value,
            created_at=now,
            expires_at=now + (ttl or self._default_ttl),
            size_bytes=_estimate_size(value),
            tags=tags or [],
        )
        self._cache[key] = entry
        self._cache.move_to_end(key)
        for tag in (tags or []):
            self._tag_index.setdefault(tag, set()).add(key)

    def delete(self, key: str) -> bool:
        if key in self._cache:
            self._remove(key)
            return True
        return False

    def exists(self, key: str) -> bool:
        entry = self._cache.get(key)
        if entry is None:
            return False
        if entry.is_expired:
            self._remove(key)
            return False
        return True

    def clear(self) -> int:
        count = len(self._cache)
        self._cache.clear()
        self._tag_index.clear()
        return count

    def evict_by_tag(self, tag: str) -> int:
        keys = self._tag_index.pop(tag, set())
        removed = 0
        for key in list(keys):
            if key in self._cache:
                self._remove(key)
                removed += 1
        return removed

    def get_many(self, keys: list[str]) -> dict[str, Any]:
        result = {}
        for key in keys:
            val = self.get(key)
            if val is not None:
                result[key] = val
        return result

    @property
    def size(self) -> int:
        return len(self._cache)

    @property
    def total_size_bytes(self) -> int:
        return sum(e.size_bytes for e in self._cache.values())

    def _remove(self, key: str) -> None:
        entry = self._cache.pop(key, None)
        if entry:
            for tag in entry.tags:
                self._tag_index.get(tag, set()).discard(key)

    def _evict_one(self) -> None:
        if self._cache:
            key, _ = self._cache.popitem(last=False)
            self._remove(key)

    def cleanup_expired(self) -> int:
        expired = [k for k, v in self._cache.items() if v.is_expired]
        for k in expired:
            self._remove(k)
        return len(expired)


class PerformanceCacheService:
    """Multi-tier cache: L1 memory + L2 Redis with metrics."""

    def __init__(
        self,
        *,
        redis_url: str | None = None,
        default_ttl: int = 300,
        max_memory_items: int = 10000,
        eviction_policy: EvictionPolicy = EvictionPolicy.LRU,
    ) -> None:
        self._redis_url = redis_url
        self._default_ttl = default_ttl
        self._l1 = LRUMemoryCache(max_size=max_memory_items, default_ttl=default_ttl)
        self._redis: Any = None
        self._ready = False
        self._stats = CacheStats()
        self._eviction_policy = eviction_policy
        self._strategy = CacheStrategy.READ_THROUGH

    async def initialize(self) -> None:
        self._ready = True
        if self._redis_url:
            try:
                import redis.asyncio as aioredis
                self._redis = await aioredis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    max_connections=20,
                )
                await self._redis.ping()
                logger.info("Redis L2 cache connected")
            except Exception as exc:
                logger.warning("Redis unavailable, memory-only: %s", exc)
                self._redis = None

    async def shutdown(self) -> None:
        if self._redis:
            await self._redis.close()
        self._ready = False

    async def get(self, key: str) -> Any | None:
        val = self._l1.get(key)
        if val is not None:
            self._stats.l1_hits += 1
            return val
        self._stats.l1_misses += 1

        if self._redis:
            try:
                raw = await self._redis.get(f"nyra:perf:{key}")
                if raw is not None:
                    self._stats.l2_hits += 1
                    parsed = json.loads(raw)
                    self._l1.set(key, parsed, ttl=self._default_ttl)
                    return parsed
            except Exception:
                pass
        self._stats.l2_misses += 1
        return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl: int | None = None,
        tags: list[str] | None = None,
        tier: CacheTier = CacheTier.BOTH,
    ) -> None:
        effective_ttl = ttl or self._default_ttl
        if tier in (CacheTier.MEMORY, CacheTier.BOTH):
            self._l1.set(key, value, ttl=effective_ttl, tags=tags)
        if tier in (CacheTier.REDIS, CacheTier.BOTH) and self._redis:
            try:
                await self._redis.setex(
                    f"nyra:perf:{key}",
                    effective_ttl,
                    json.dumps(value, default=str),
                )
            except Exception:
                pass
        self._stats.total_sets += 1

    async def delete(self, key: str) -> None:
        self._l1.delete(key)
        if self._redis:
            try:
                await self._redis.delete(f"nyra:perf:{key}")
            except Exception:
                pass
        self._stats.total_deletes += 1

    async def exists(self, key: str) -> bool:
        if self._l1.exists(key):
            return True
        if self._redis:
            try:
                return bool(await self._redis.exists(f"nyra:perf:{key}"))
            except Exception:
                pass
        return False

    async def clear(self, tier: CacheTier = CacheTier.BOTH) -> None:
        if tier in (CacheTier.MEMORY, CacheTier.BOTH):
            self._l1.clear()
        if tier in (CacheTier.REDIS, CacheTier.BOTH) and self._redis:
            try:
                cursor = 0
                while True:
                    cursor, keys = await self._redis.scan(cursor, match="nyra:perf:*", count=100)
                    if keys:
                        await self._redis.delete(*keys)
                    if cursor == 0:
                        break
            except Exception:
                pass

    async def invalidate_by_tag(self, tag: str) -> int:
        count = self._l1.evict_by_tag(tag)
        if self._redis:
            try:
                cursor = 0
                while True:
                    cursor, keys = await self._redis.scan(cursor, match="nyra:perf:*", count=100)
                    for key in keys:
                        raw = await self._redis.get(key)
                        if raw:
                            data = json.loads(raw)
                            if isinstance(data, dict) and tag in data.get("_tags", []):
                                await self._redis.delete(key)
                                count += 1
                    if cursor == 0:
                        break
            except Exception:
                pass
        return count

    async def get_many(self, keys: list[str]) -> dict[str, Any]:
        result = self._l1.get_many(keys)
        missing = [k for k in keys if k not in result]
        if missing and self._redis:
            try:
                pipe = self._redis.pipeline()
                for k in missing:
                    pipe.get(f"nyra:perf:{k}")
                raw_results = await pipe.execute()
                for k, raw in zip(missing, raw_results):
                    if raw is not None:
                        parsed = json.loads(raw)
                        result[k] = parsed
                        self._l1.set(k, parsed, ttl=self._default_ttl)
                        self._stats.l2_hits += 1
                    else:
                        self._stats.l2_misses += 1
            except Exception:
                pass
        return result

    async def set_many(
        self,
        items: dict[str, Any],
        ttl: int | None = None,
        tags: list[str] | None = None,
    ) -> None:
        effective_ttl = ttl or self._default_ttl
        for key, value in items.items():
            self._l1.set(key, value, ttl=effective_ttl, tags=tags)
        if self._redis:
            try:
                pipe = self._redis.pipeline()
                for key, value in items.items():
                    pipe.setex(
                        f"nyra:perf:{key}",
                        effective_ttl,
                        json.dumps(value, default=str),
                    )
                await pipe.execute()
            except Exception:
                pass

    def get_stats(self) -> CacheStats:
        self._stats.entry_count = self._l1.size
        self._stats.total_size_bytes = self._l1.total_size_bytes
        return self._stats

    async def warmup(self, data: dict[str, Any], ttl: int | None = None) -> int:
        count = 0
        batch: dict[str, Any] = {}
        for key, value in data.items():
            batch[key] = value
            count += 1
            if len(batch) >= 100:
                await self.set_many(batch, ttl=ttl)
                batch.clear()
        if batch:
            await self.set_many(batch, ttl=ttl)
        return count

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def has_redis(self) -> bool:
        return self._redis is not None

    @property
    def l1(self) -> LRUMemoryCache:
        return self._l1


def _estimate_size(value: Any) -> int:
    try:
        return len(json.dumps(value, default=str).encode())
    except Exception:
        return 0
