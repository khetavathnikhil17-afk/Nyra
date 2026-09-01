"""Tests for performance.cache_service — LRUMemoryCache and PerformanceCacheService."""

import asyncio
import pytest
from performance.cache_service import LRUMemoryCache, PerformanceCacheService


class TestLRUMemoryCache:
    def setup_method(self):
        self.cache = LRUMemoryCache(max_size=5, default_ttl=60)

    def test_set_get(self):
        self.cache.set("k", "v")
        assert self.cache.get("k") == "v"

    def test_get_missing(self):
        assert self.cache.get("missing") is None

    def test_eviction(self):
        for i in range(10):
            self.cache.set(f"k{i}", f"v{i}")
        assert self.cache.size <= 5

    def test_lru_ordering(self):
        for i in range(5):
            self.cache.set(f"k{i}", f"v{i}")
        self.cache.get("k0")
        self.cache.set("k_new", "new")
        assert self.cache.get("k0") == "v0"
        assert self.cache.get("k1") is None

    def test_delete(self):
        self.cache.set("k", "v")
        assert self.cache.delete("k") is True
        assert self.cache.get("k") is None

    def test_delete_missing(self):
        assert self.cache.delete("missing") is False

    def test_exists(self):
        self.cache.set("k", "v")
        assert self.cache.exists("k") is True
        assert self.cache.exists("missing") is False

    def test_clear(self):
        self.cache.set("a", 1)
        self.cache.set("b", 2)
        count = self.cache.clear()
        assert count == 2
        assert self.cache.size == 0

    def test_tags(self):
        self.cache.set("k", "v", tags=["user:1"])
        evicted = self.cache.evict_by_tag("user:1")
        assert evicted == 1

    def test_cleanup_expired(self):
        self.cache.set("k", "v", ttl=-1)
        cleaned = self.cache.cleanup_expired()
        assert cleaned == 1

    def test_get_many(self):
        self.cache.set("a", 1)
        self.cache.set("b", 2)
        result = self.cache.get_many(["a", "b", "c"])
        assert result == {"a": 1, "b": 2}

    def test_total_size_bytes(self):
        self.cache.set("k", "value")
        assert self.cache.total_size_bytes > 0


class TestPerformanceCacheService:
    @pytest.fixture
    def cache(self):
        return PerformanceCacheService(default_ttl=60, max_memory_items=100)

    @pytest.mark.asyncio
    async def test_initialize(self, cache):
        await cache.initialize()
        assert cache.is_ready is True

    @pytest.mark.asyncio
    async def test_set_get_memory(self, cache):
        await cache.initialize()
        await cache.set("key", "value")
        result = await cache.get("key")
        assert result == "value"

    @pytest.mark.asyncio
    async def test_get_missing(self, cache):
        await cache.initialize()
        result = await cache.get("missing")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete(self, cache):
        await cache.initialize()
        await cache.set("key", "value")
        await cache.delete("key")
        assert await cache.get("key") is None

    @pytest.mark.asyncio
    async def test_exists(self, cache):
        await cache.initialize()
        await cache.set("key", "value")
        assert await cache.exists("key") is True
        assert await cache.exists("missing") is False

    @pytest.mark.asyncio
    async def test_clear(self, cache):
        await cache.initialize()
        await cache.set("a", 1)
        await cache.set("b", 2)
        await cache.clear()
        assert await cache.get("a") is None

    @pytest.mark.asyncio
    async def test_set_many(self, cache):
        await cache.initialize()
        await cache.set_many({"a": 1, "b": 2})
        assert await cache.get("a") == 1
        assert await cache.get("b") == 2

    @pytest.mark.asyncio
    async def test_get_many(self, cache):
        await cache.initialize()
        await cache.set("a", 1)
        result = await cache.get_many(["a", "missing"])
        assert result == {"a": 1}

    @pytest.mark.asyncio
    async def test_warmup(self, cache):
        await cache.initialize()
        count = await cache.warmup({"a": 1, "b": 2, "c": 3})
        assert count == 3
        assert await cache.get("a") == 1

    @pytest.mark.asyncio
    async def test_stats(self, cache):
        await cache.initialize()
        await cache.set("k", "v")
        await cache.get("k")
        await cache.get("miss")
        stats = cache.get_stats()
        assert stats.l1_hits >= 1
        assert stats.l1_misses >= 1

    @pytest.mark.asyncio
    async def test_shutdown(self, cache):
        await cache.initialize()
        await cache.shutdown()
        assert cache.is_ready is False

    @pytest.mark.asyncio
    async def test_invalidate_by_tag(self, cache):
        await cache.initialize()
        await cache.set("k1", "v1", tags=["user:1"])
        await cache.set("k2", "v2", tags=["user:2"])
        count = await cache.invalidate_by_tag("user:1")
        assert count >= 1

    @pytest.mark.asyncio
    async def test_has_redis_false(self, cache):
        await cache.initialize()
        assert cache.has_redis is False
