"""Tests for performance.llm_cache, tool_cache, memory_optimizer, profiler, dashboard."""

import asyncio
import pytest
from performance.llm_cache import LLMResponseCache
from performance.tool_cache import ToolResultCache
from performance.memory_optimizer import MemoryRetrievalOptimizer, MemoryIndex, _tokenize
from performance.profiler import PerformanceProfiler, ProfilerContextManager
from performance.dashboard import PerformanceDashboard
from performance.interfaces import LLMCacheConfig, ProfileMode, ProfilingSnapshot


class TestLLMResponseCache:
    @pytest.mark.asyncio
    async def test_set_get(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.0, {"text": "hello"})
        result = await cache.get(messages, "gpt-4", 0.0)
        assert result is not None
        assert result["text"] == "hello"

    @pytest.mark.asyncio
    async def test_miss(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        result = await cache.get(messages, "gpt-4", 0.0)
        assert result is None

    @pytest.mark.asyncio
    async def test_no_cache_nonzero_temp(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.5, {"text": "hello"})
        result = await cache.get(messages, "gpt-4", 0.5)
        assert result is None

    @pytest.mark.asyncio
    async def test_invalidate(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.0, {"text": "hello"})
        result = await cache.invalidate(messages, "gpt-4", 0.0)
        assert result is True

    @pytest.mark.asyncio
    async def test_clear(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.0, {"text": "hello"})
        await cache.clear()
        result = await cache.get(messages, "gpt-4", 0.0)
        assert result is None

    @pytest.mark.asyncio
    async def test_stats(self):
        cache = LLMResponseCache()
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.0, {"text": "hello"})
        await cache.get(messages, "gpt-4", 0.0)
        stats = cache.get_stats()
        assert stats["hits"] >= 1

    @pytest.mark.asyncio
    async def test_disabled(self):
        cache = LLMResponseCache(LLMCacheConfig(enabled=False))
        messages = [{"role": "user", "content": "hi"}]
        await cache.set(messages, "gpt-4", 0.0, {"text": "hello"})
        result = await cache.get(messages, "gpt-4", 0.0)
        assert result is None


class TestToolResultCache:
    @pytest.mark.asyncio
    async def test_set_get(self):
        cache = ToolResultCache()
        await cache.set("weather", {"city": "NY"}, {"temp": 72})
        result = await cache.get("weather", {"city": "NY"})
        assert result["result"]["temp"] == 72

    @pytest.mark.asyncio
    async def test_miss(self):
        cache = ToolResultCache()
        result = await cache.get("weather", {"city": "NY"})
        assert result is None

    @pytest.mark.asyncio
    async def test_invalidate(self):
        cache = ToolResultCache()
        await cache.set("weather", {"city": "NY"}, {"temp": 72})
        await cache.invalidate("weather", {"city": "NY"})
        assert await cache.get("weather", {"city": "NY"}) is None

    @pytest.mark.asyncio
    async def test_invalidate_tool(self):
        cache = ToolResultCache()
        await cache.set("weather", {"city": "NY"}, {"temp": 72})
        await cache.set("weather", {"city": "LA"}, {"temp": 85})
        count = await cache.invalidate_tool("weather")
        assert count == 2

    @pytest.mark.asyncio
    async def test_stats(self):
        cache = ToolResultCache()
        await cache.set("t", {"a": 1}, {"r": 1})
        await cache.get("t", {"a": 1})
        stats = cache.get_stats()
        assert stats["hits"] >= 1

    @pytest.mark.asyncio
    async def test_reset_stats(self):
        cache = ToolResultCache()
        await cache.set("t", {"a": 1}, {"r": 1})
        cache.reset_stats()
        stats = cache.get_stats()
        assert stats["hits"] == 0


class TestMemoryIndex:
    def test_add_search(self):
        idx = MemoryIndex()
        idx.add("m1", "the quick brown fox")
        idx.add("m2", "lazy dog sleeps")
        results = idx.search("quick fox")
        assert len(results) >= 1
        assert results[0][0] == "m1"

    def test_remove(self):
        idx = MemoryIndex()
        idx.add("m1", "hello world")
        idx.remove("m1")
        assert idx.document_count == 0

    def test_empty_search(self):
        idx = MemoryIndex()
        results = idx.search("")
        assert results == []

    def test_index_size(self):
        idx = MemoryIndex()
        idx.add("m1", "hello world")
        assert idx.index_size > 0


class TestMemoryRetrievalOptimizer:
    @pytest.mark.asyncio
    async def test_index_and_search(self):
        opt = MemoryRetrievalOptimizer()
        opt.index_memory("m1", "user likes cats")
        results = await opt.search("cats")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_cache_hit(self):
        opt = MemoryRetrievalOptimizer()
        opt.index_memory("m1", "user likes dogs")
        r1 = await opt.search("dogs")
        r2 = await opt.search("dogs")
        assert r1 == r2

    @pytest.mark.asyncio
    async def test_batch_retrieve(self):
        opt = MemoryRetrievalOptimizer()
        opt.index_memory("m1", "cats are great")
        results = await opt.batch_retrieve(["cats", "dogs"])
        assert "cats" in results

    @pytest.mark.asyncio
    async def test_invalidate_user(self):
        opt = MemoryRetrievalOptimizer()
        opt.index_memory("m1", "user data")
        await opt.search("user", user_id="u1")
        count = await opt.invalidate_user("u1")
        assert count >= 0

    @pytest.mark.asyncio
    async def test_stats(self):
        opt = MemoryRetrievalOptimizer()
        stats = opt.get_stats()
        assert "searches" in stats

    @pytest.mark.asyncio
    async def test_remove_memory(self):
        opt = MemoryRetrievalOptimizer()
        opt.index_memory("m1", "quick brown fox")
        opt.remove_memory("m1")
        assert opt._index.document_count == 0


class TestTokenize:
    def test_basic(self):
        assert _tokenize("Hello, World!") == ["hello", "world"]

    def test_empty(self):
        assert _tokenize("") == []

    def test_numbers(self):
        assert _tokenize("test 123") == ["test", "123"]


class TestPerformanceProfiler:
    def test_record(self):
        profiler = PerformanceProfiler()
        profiler.record("test", 10.0)
        profiler.record("test", 20.0)
        result = profiler.get_result("test")
        assert result is not None
        assert result.total_calls == 2
        assert result.avg_time_ms == 15.0

    def test_start_stop(self):
        profiler = PerformanceProfiler()
        profiler.start("op")
        result = profiler.stop("op")
        assert result >= 0

    def test_get_all_results(self):
        profiler = PerformanceProfiler()
        profiler.record("a", 5.0)
        profiler.record("b", 10.0)
        results = profiler.get_all_results()
        assert len(results) == 2

    def test_get_top_slow(self):
        profiler = PerformanceProfiler()
        profiler.record("fast", 1.0)
        profiler.record("slow", 100.0)
        top = profiler.get_top_slow(1)
        assert top[0].operation == "slow"

    def test_get_summary(self):
        profiler = PerformanceProfiler()
        profiler.record("a", 5.0)
        summary = profiler.get_summary()
        assert summary["total_operations"] == 1

    def test_reset(self):
        profiler = PerformanceProfiler()
        profiler.record("a", 5.0)
        profiler.reset()
        assert len(profiler.get_all_results()) == 0

    def test_memory_snapshot(self):
        profiler = PerformanceProfiler()
        mem = profiler.get_memory_snapshot()
        assert "gc_gen0" in mem

    def test_percentiles(self):
        profiler = PerformanceProfiler()
        for i in range(100):
            profiler.record("test", float(i))
        result = profiler.get_result("test")
        assert result.p50_ms >= 0
        assert result.p99_ms >= 0

    def test_min_max(self):
        profiler = PerformanceProfiler()
        profiler.record("test", 5.0)
        profiler.record("test", 50.0)
        result = profiler.get_result("test")
        assert result.min_time_ms == 5.0
        assert result.max_time_ms == 50.0


class TestProfilerContextManager:
    @pytest.mark.asyncio
    async def test_async_context(self):
        profiler = PerformanceProfiler()
        async with ProfilerContextManager(profiler, "op") as ctx:
            await asyncio.sleep(0.01)
        assert ctx.duration_ms >= 0

    def test_sync_context(self):
        profiler = PerformanceProfiler()
        with ProfilerContextManager(profiler, "op") as ctx:
            pass
        assert ctx.duration_ms >= 0


class TestPerformanceDashboard:
    def test_record_snapshot(self):
        dash = PerformanceDashboard()
        snap = ProfilingSnapshot(cpu_percent=50, memory_mb=256)
        dash.record_snapshot(snap)
        assert len(dash.get_snapshots()) == 1

    def test_health_check(self):
        dash = PerformanceDashboard()
        health = dash.health_check()
        assert health["status"] == "healthy"

    def test_alerts(self):
        dash = PerformanceDashboard()
        dash._add_alert("test", "alert msg")
        alerts = dash.get_alerts()
        assert len(alerts) == 1

    def test_clear_alerts(self):
        dash = PerformanceDashboard()
        dash._add_alert("test", "msg")
        dash.clear_alerts()
        assert len(dash.get_alerts()) == 0

    def test_threshold_alert(self):
        dash = PerformanceDashboard()
        snap = ProfilingSnapshot(avg_latency_1m=500)
        dash.record_snapshot(snap)
        alerts = dash.get_alerts()
        assert any(a["type"] == "high_latency" for a in alerts)

    def test_custom_metric(self):
        dash = PerformanceDashboard()
        dash.record_custom_metric("custom", 42)
        data = dash.get_dashboard_data()
        assert data["custom_metrics"]["custom"] == 42

    def test_set_threshold(self):
        dash = PerformanceDashboard()
        dash.set_threshold("latency_ms", 100.0)
        assert dash._thresholds["latency_ms"] == 100.0

    def test_get_dashboard_data(self):
        dash = PerformanceDashboard()
        data = dash.get_dashboard_data()
        assert "timestamp" in data
        assert "current" in data

    def test_health_degraded(self):
        dash = PerformanceDashboard()
        snap = ProfilingSnapshot(avg_latency_1m=500)
        dash.record_snapshot(snap)
        health = dash.health_check()
        assert health["status"] == "degraded"
