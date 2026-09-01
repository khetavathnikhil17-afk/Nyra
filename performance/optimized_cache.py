"""
Optimized Cache Service — LRU eviction, O(1) operations, compression, namespacing.

Production-grade caching with Redis backend support.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import zlib
from collections import OrderedDict
from typing import Any, Optional

logger = logging.getLogger("nyra.performance.optimized_cache")


class OptimizedCacheService:
    """
    Production-grade cache with O(1) LRU eviction, Redis backend, and compression.

    Features:
    - O(1) LRU eviction via OrderedDict
    - Tiered caching (L1 memory + L2 Redis)
    - Optional compression for large values
    - Namespaced keys
    - Tag-based invalidation
    - Cache hit/miss metrics
    """

    def __init__(
        self,
        *,
        redis_url: Optional[str] = None,
        default_ttl_seconds: int = 300,
        max_memory_items: int = 50000,
        enable_compression: bool = True,
        compression_threshold: int = 1024,
        namespace: str = "nyra",
    ) -> None:
        self._redis_url = redis_url
        self._default_ttl = default_ttl_seconds
        self._max_memory = max_memory_items
        self._enable_compression = enable_compression
        self._compression_threshold = compression_threshold
        self._namespace = namespace

        # L1: Memory cache with O(1) LRU via OrderedDict
        self._memory: OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._tags: dict[str, set[str]] = {}
        self._key_tags: dict[str, set[str]] = {}

        # L2: Redis
        self._redis: Any = None
        self._ready = False

        # Metrics
        self._hits = 0
        self._misses = 0
        self._sets = 0
        self._evictions = 0

    async def initialize(self) -> None:
        """Initialize cache backends."""
        self._ready = True
        if self._redis_url:
            try:
                import redis.asyncio as aioredis
                self._redis = await aioredis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_keepalive=True,
                    keepalive_delay=30,
                )
                await self._redis.ping()
                logger.info("Redis cache connected: %s", self._redis_url)
            except Exception as exc:
                logger.warning("Redis unavailable, using memory-only: %s", exc)
                self._redis = None
        else:
            logger.info("Using memory-only cache")

    async def shutdown(self) -> None:
        """Close cache connections."""
        if self._redis:
            await self._redis.close()
        self._ready = False

    def _namespaced_key(self, key: str) -> str:
        """Get namespaced key."""
        return f"{self._namespace}:cache:{key}"

    def _compress(self, value: str) -> bytes:
        """Compress value if above threshold."""
        data = value.encode("utf-8")
        if self._enable_compression and len(data) > self._compression_threshold:
            compressed = zlib.compress(data, level=6)
            if len(compressed) < len(data):
                return b"\x01" + compressed  # Prefix byte indicates compression
        return b"\x00" + data  # Prefix byte indicates no compression

    def _decompress(self, data: bytes) -> str:
        """Decompress value."""
        if data[:1] == b"\x01":
            return zlib.decompress(data[1:]).decode("utf-8")
        return data[1:].decode("utf-8")

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache (L1 memory, then L2 Redis)."""
        # L1: Memory (O(1) lookup + move to end for LRU)
        entry = self._memory.get(key)
        if entry is not None:
            value, expires_at = entry
            if expires_at > time.time():
                self._memory.move_to_end(key)
                self._hits += 1
                return value
            # Expired
            del self._memory[key]
            self._evictions += 1

        # L2: Redis
        if self._redis:
            try:
                raw = await self._redis.get(self._namespaced_key(key))
                if raw is not None:
                    decompressed = self._decompress(raw.encode("latin-1") if isinstance(raw, str) else raw)
                    value = json.loads(decompressed)
                    # Promote to L1
                    self._memory[key] = (value, time.time() + self._default_ttl)
                    self._memory.move_to_end(key)
                    self._hits += 1
                    return value
            except Exception as exc:
                logger.debug("Redis get failed: %s", exc)

        self._misses += 1
        return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
        tags: Optional[list[str]] = None,
    ) -> None:
        """Set a value in cache (L1 memory + L2 Redis)."""
        ttl = ttl_seconds or self._default_ttl
        expires_at = time.time() + ttl

        # L1: Memory with O(1) LRU eviction
        if len(self._memory) >= self._max_memory:
            self._evict_lru()

        self._memory[key] = (value, expires_at)
        self._memory.move_to_end(key)
        self._sets += 1

        # Tag tracking
        if tags:
            key_set = self._key_tags.setdefault(key, set())
            for tag in tags:
                key_set.add(tag)
                self._tags.setdefault(tag, set()).add(key)

        # L2: Redis with compression
        if self._redis:
            try:
                serialized = json.dumps(value, default=str)
                compressed = self._compress(serialized)
                await self._redis.setex(
                    self._namespaced_key(key),
                    ttl,
                    compressed.decode("latin-1"),
                )
            except Exception as exc:
                logger.debug("Redis set failed: %s", exc)

    async def delete(self, key: str) -> None:
        """Delete a key from both caches."""
        self._memory.pop(key, None)

        if key in self._key_tags:
            for tag in self._key_tags.pop(key):
                tag_keys = self._tags.get(tag)
                if tag_keys:
                    tag_keys.discard(key)
                    if not tag_keys:
                        del self._tags[tag]

        if self._redis:
            try:
                await self._redis.delete(self._namespaced_key(key))
            except Exception as exc:
                logger.debug("Redis delete failed: %s", exc)

    async def exists(self, key: str) -> bool:
        """Check if a key exists in either cache."""
        entry = self._memory.get(key)
        if entry is not None:
            _, expires_at = entry
            if expires_at > time.time():
                return True
            del self._memory[key]

        if self._redis:
            try:
                return bool(await self._redis.exists(self._namespaced_key(key)))
            except Exception:
                pass

        return False

    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern. Returns count deleted."""
        count = 0

        # Memory
        keys_to_delete = [
            k for k in self._memory
            if pattern.replace("*", "") in k
        ]
        for k in keys_to_delete:
            await self.delete(k)
            count += 1

        # Redis
        if self._redis:
            try:
                cursor = 0
                while True:
                    cursor, keys = await self._redis.scan(
                        cursor, match=f"{self._namespace}:cache:{pattern}", count=100,
                    )
                    if keys:
                        count += await self._redis.delete(*keys)
                    if cursor == 0:
                        break
            except Exception as exc:
                logger.debug("Redis delete_pattern failed: %s", exc)

        return count

    async def invalidate_tag(self, tag: str) -> int:
        """Delete all cache entries associated with a tag."""
        keys = self._tags.pop(tag, set())
        count = 0
        for key in list(keys):
            if key in self._memory:
                del self._memory[key]
                count += 1
            if key in self._key_tags:
                self._key_tags[key].discard(tag)
                if not self._key_tags[key]:
                    del self._key_tags[key]
        return count

    async def clear(self) -> None:
        """Clear all cache entries."""
        self._memory.clear()
        self._tags.clear()
        self._key_tags.clear()
        if self._redis:
            try:
                keys = []
                async for key in self._redis.scan_iter(f"{self._namespace}:cache:*"):
                    keys.append(key)
                if keys:
                    await self._redis.delete(*keys)
            except Exception as exc:
                logger.debug("Redis clear failed: %s", exc)

    def _evict_lru(self) -> None:
        """O(1) LRU eviction — remove oldest entries."""
        evict_count = max(1, len(self._memory) // 20)  # Evict 5%
        for _ in range(evict_count):
            if self._memory:
                self._memory.popitem(last=False)
                self._evictions += 1

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total = self._hits + self._misses
        return {
            "hits": self._hits,
            "misses": self._misses,
            "hit_ratio": self._hits / total if total > 0 else 0.0,
            "sets": self._sets,
            "evictions": self._evictions,
            "memory_size": len(self._memory),
            "max_memory": self._max_memory,
            "has_redis": self._redis is not None,
        }

    @property
    def memory_size(self) -> int:
        return len(self._memory)

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def has_redis(self) -> bool:
        return self._redis is not None
