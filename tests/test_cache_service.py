"""Tests for cache service."""

import asyncio
import pytest
from services.cache_service import CacheService


@pytest.fixture
async def cache():
    c = CacheService(default_ttl_seconds=5, max_memory_items=100)
    await c.initialize()
    yield c
    await c.shutdown()


@pytest.mark.asyncio
async def test_set_and_get(cache):
    await cache.set("key1", "value1")
    result = await cache.get("key1")
    assert result == "value1"


@pytest.mark.asyncio
async def test_get_missing(cache):
    result = await cache.get("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_delete(cache):
    await cache.set("key1", "value1")
    await cache.delete("key1")
    result = await cache.get("key1")
    assert result is None


@pytest.mark.asyncio
async def test_exists(cache):
    assert not await cache.exists("key1")
    await cache.set("key1", "value1")
    assert await cache.exists("key1")


@pytest.mark.asyncio
async def test_clear(cache):
    await cache.set("a", 1)
    await cache.set("b", 2)
    await cache.clear()
    assert await cache.get("a") is None
    assert await cache.get("b") is None


@pytest.mark.asyncio
async def test_memory_size(cache):
    assert cache.memory_size == 0
    await cache.set("a", 1)
    assert cache.memory_size == 1


def test_has_redis(cache):
    assert cache.has_redis is False


def test_is_ready(cache):
    assert cache.is_ready is True


@pytest.mark.asyncio
async def test_complex_value(cache):
    data = {"users": [1, 2, 3], "nested": {"key": "val"}}
    await cache.set("complex", data)
    result = await cache.get("complex")
    assert result == data


@pytest.mark.asyncio
async def test_delete_pattern(cache):
    await cache.set("user:1:name", "Alice")
    await cache.set("user:2:name", "Bob")
    await cache.set("other:key", "val")
    deleted = await cache.delete_pattern("user:")
    assert deleted >= 2
