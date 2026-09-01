"""
Tests for Performance Optimization — Benchmarks, Stress, Recovery, Limits.
"""

from __future__ import annotations

import asyncio
import gc
import os
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ────────────────────────── Production Limits ──────────────────────────


class TestProductionLimits:
    """Tests for production limits configuration."""

    def test_limits_singleton(self):
        from performance.production_limits import get_limits, ProductionLimits
        limits = get_limits()
        assert isinstance(limits, ProductionLimits)
        assert limits.max_concurrent_requests > 0

    def test_default_limits(self):
        from performance.production_limits import get_limits
        limits = get_limits()
        assert limits.max_concurrent_requests == 1000
        assert limits.max_concurrent_conversations == 500
        assert limits.max_websocket_sessions == 500
        assert limits.max_cache_items == 50000
        assert limits.max_background_workers == 10
        assert limits.db_pool_size == 20

    def test_env_overrides(self):
        os.environ["NYRA_MAX_CONCURRENT_REQUESTS"] = "2000"
        from performance.production_limits import ProductionLimits
        limits = ProductionLimits()
        assert limits.max_concurrent_requests == 2000
        del os.environ["NYRA_MAX_CONCURRENT_REQUESTS"]

    def test_rate_limits(self):
        from performance.production_limits import get_limits
        limits = get_limits()
        assert limits.api_rate_limit_per_minute == 60
        assert limits.auth_rate_limit_per_minute == 10
        assert limits.ai_rate_limit_per_minute == 30


# ────────────────────────── Optimized Cache ──────────────────────────


class TestOptimizedCache:
    """Tests for optimized cache service."""

    @pytest.mark.asyncio
    async def test_cache_set_get(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService()
        await cache.initialize()
        await cache.set("key1", "value1")
        result = await cache.get("key1")
        assert result == "value1"

    @pytest.mark.asyncio
    async def test_cache_expiration(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService(default_ttl_seconds=0)
        await cache.initialize()
        await cache.set("key1", "value1")
        await asyncio.sleep(0.01)
        result = await cache.get("key1")
        assert result is None

    @pytest.mark.asyncio
    async def test_cache_lru_eviction(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService(max_memory_items=5)
        await cache.initialize()
        for i in range(10):
            await cache.set(f"key{i}", f"value{i}")
        assert cache.memory_size <= 5

    @pytest.mark.asyncio
    async def test_cache_delete(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService()
        await cache.initialize()
        await cache.set("key1", "value1")
        await cache.delete("key1")
        result = await cache.get("key1")
        assert result is None

    @pytest.mark.asyncio
    async def test_cache_stats(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService()
        await cache.initialize()
        await cache.set("key1", "value1")
        await cache.get("key1")
        await cache.get("missing")
        stats = cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["hit_ratio"] == 0.5

    @pytest.mark.asyncio
    async def test_cache_compression(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService(enable_compression=True, compression_threshold=10)
        await cache.initialize()
        large_value = "x" * 1000
        await cache.set("large", large_value)
        result = await cache.get("large")
        assert result == large_value

    @pytest.mark.asyncio
    async def test_cache_namespacing(self):
        from performance.optimized_cache import OptimizedCacheService
        cache = OptimizedCacheService(namespace="test")
        await cache.initialize()
        assert cache._namespaced_key("key1") == "test:cache:key1"


# ────────────────────────── Benchmark Suite ──────────────────────────


class TestBenchmarkSuite:
    """Tests for benchmark suite."""

    @pytest.mark.asyncio
    async def test_async_benchmark(self):
        from performance.benchmark_suite import PerformanceBenchmark
        bench = PerformanceBenchmark()

        async def test_fn():
            await asyncio.sleep(0.001)

        result = await bench.run("test", test_fn, iterations=10, warmup=2)
        assert result.iterations == 10
        assert result.avg_time_ms > 0
        assert result.throughput_per_sec > 0

    def test_sync_benchmark(self):
        from performance.benchmark_suite import PerformanceBenchmark
        bench = PerformanceBenchmark()

        def test_fn():
            time.sleep(0.001)

        result = bench.run_sync("test", test_fn, iterations=10, warmup=2)
        assert result.iterations == 10
        assert result.avg_time_ms > 0

    def test_benchmark_report(self):
        from performance.benchmark_suite import PerformanceBenchmark
        bench = PerformanceBenchmark()

        def test_fn():
            pass

        bench.run_sync("test", test_fn, iterations=5)
        report = bench.get_report()
        assert "test" in report
        assert "Benchmark Report" in report

    def test_benchmark_suite_summary(self):
        from performance.benchmark_suite import PerformanceBenchmark
        bench = PerformanceBenchmark()

        def test_fn():
            pass

        bench.run_sync("test", test_fn, iterations=5)
        suite = bench.get_suite()
        summary = suite.get_summary()
        assert summary["total_benchmarks"] == 1


# ────────────────────────── Stress Framework ──────────────────────────


class TestStressFramework:
    """Tests for stress testing framework."""

    @pytest.mark.asyncio
    async def test_stress_test(self):
        from performance.stress_framework import StressTest
        stress = StressTest()

        async def test_fn(user_id: int):
            await asyncio.sleep(0.001)

        result = await stress.run(
            "test", test_fn, concurrent_users=5, duration_seconds=1.0,
        )
        assert result.concurrent_users == 5
        assert result.total_requests > 0

    @pytest.mark.asyncio
    async def test_stress_test_summary(self):
        from performance.stress_framework import StressTest
        stress = StressTest()

        async def test_fn(user_id: int):
            await asyncio.sleep(0.001)

        await stress.run("test", test_fn, concurrent_users=3, duration_seconds=0.5)
        summary = stress.get_summary()
        assert summary["total_tests"] == 1

    def test_stress_report(self):
        from performance.stress_framework import StressTest
        stress = StressTest()
        report = stress.get_report()
        assert "Stress Test Report" in report


# ────────────────────────── Failure Recovery ──────────────────────────


class TestFailureRecovery:
    """Tests for failure recovery framework."""

    @pytest.mark.asyncio
    async def test_recovery_tester(self):
        from performance.failure_recovery import FailureRecoveryTester, FailureScenario

        tester = FailureRecoveryTester()

        async def inject():
            pass

        async def recover():
            pass

        async def verify():
            return True

        scenario = FailureScenario(
            name="test",
            description="Test scenario",
            inject_fn=inject,
            recover_fn=recover,
            verify_fn=verify,
        )
        tester.register_scenario(scenario)
        result = await tester.test_scenario(scenario)
        assert result.success

    @pytest.mark.asyncio
    async def test_recovery_summary(self):
        from performance.failure_recovery import FailureRecoveryTester, FailureScenario

        tester = FailureRecoveryTester()

        async def inject():
            pass

        async def recover():
            pass

        async def verify():
            return True

        scenario = FailureScenario(
            name="test",
            description="Test scenario",
            inject_fn=inject,
            recover_fn=recover,
            verify_fn=verify,
        )
        tester.register_scenario(scenario)
        await tester.test_scenario(scenario)
        summary = tester.get_summary()
        assert summary["total_scenarios"] == 1
        assert summary["passed"] == 1


# ────────────────────────── Database Optimization ──────────────────────────


class TestDatabaseOptimization:
    """Tests for database optimization."""

    def test_database_optimizer(self):
        from performance.database_optimizer import DatabaseOptimizer
        optimizer = DatabaseOptimizer()
        optimizer.record_query("SELECT 1", 10.0)
        stats = optimizer.get_query_stats()
        assert stats["total_unique_queries"] == 1

    def test_slow_query_detection(self):
        from performance.database_optimizer import DatabaseOptimizer
        optimizer = DatabaseOptimizer(slow_query_threshold_ms=50.0)
        optimizer.record_query("SELECT * FROM users", 100.0)
        slow = optimizer.get_slow_queries()
        assert len(slow) == 1

    def test_query_normalization(self):
        from performance.database_optimizer import _normalize_query
        q1 = "SELECT * FROM users WHERE id = 123"
        q2 = "SELECT * FROM users WHERE id = 456"
        assert _normalize_query(q1) == _normalize_query(q2)


# ────────────────────────── Profiler ──────────────────────────


class TestProfiler:
    """Tests for performance profiler."""

    def test_profiler_record(self):
        from performance.profiler import PerformanceProfiler
        profiler = PerformanceProfiler()
        profiler.record("test", 10.0)
        result = profiler.get_result("test")
        assert result is not None
        assert result.total_calls == 1
        assert result.avg_time_ms == 10.0

    def test_profiler_percentiles(self):
        from performance.profiler import PerformanceProfiler
        profiler = PerformanceProfiler()
        for i in range(100):
            profiler.record("test", float(i))
        result = profiler.get_result("test")
        assert result.p50_ms == 50.0
        assert result.p95_ms == 95.0

    def test_profiler_summary(self):
        from performance.profiler import PerformanceProfiler
        profiler = PerformanceProfiler()
        profiler.record("test", 10.0)
        summary = profiler.get_summary()
        assert summary["total_operations"] == 1

    def test_profiler_memory_snapshot(self):
        from performance.profiler import PerformanceProfiler
        profiler = PerformanceProfiler()
        snapshot = profiler.get_memory_snapshot()
        assert "gc_gen0" in snapshot
        assert "objects_tracked" in snapshot


# ────────────────────────── Connection Pool ──────────────────────────


class TestConnectionPool:
    """Tests for connection pool."""

    def test_pool_stats(self):
        from performance.connection_pool import DatabaseConnectionPool
        pool = DatabaseConnectionPool("sqlite+aiosqlite:///:memory:")
        stats = pool.get_stats()
        assert hasattr(stats, "active_connections")

    def test_pool_percentiles(self):
        from performance.connection_pool import DatabaseConnectionPool
        pool = DatabaseConnectionPool("sqlite+aiosqlite:///:memory:")
        pool._acquire_times = [1.0, 2.0, 3.0, 4.0, 5.0]
        percentiles = pool.get_acquire_latency_percentiles()
        assert "p50" in percentiles
        assert "p95" in percentiles


# ────────────────────────── Documentation ──────────────────────────


class TestPerformanceDocumentation:
    """Tests for performance documentation."""

    def test_performance_guide_exists(self):
        doc = Path(__file__).parent.parent / "PERFORMANCE_GUIDE.md"
        assert doc.exists()

    def test_scaling_guide_exists(self):
        doc = Path(__file__).parent.parent / "SCALING_GUIDE.md"
        assert doc.exists()

    def test_benchmark_results_exists(self):
        doc = Path(__file__).parent.parent / "BENCHMARK_RESULTS.md"
        assert doc.exists()

    def test_capacity_planning_exists(self):
        doc = Path(__file__).parent.parent / "CAPACITY_PLANNING.md"
        assert doc.exists()

    def test_performance_guide_content(self):
        doc = Path(__file__).parent.parent / "PERFORMANCE_GUIDE.md"
        content = doc.read_text(encoding="utf-8")
        assert "Database Optimization" in content
        assert "Cache Optimization" in content
        assert "Async Optimization" in content

    def test_scaling_guide_content(self):
        doc = Path(__file__).parent.parent / "SCALING_GUIDE.md"
        content = doc.read_text(encoding="utf-8")
        assert "Horizontal Scaling" in content
        assert "Vertical Scaling" in content
        assert "Capacity Planning" in content


# ────────────────────────── Performance Modules ──────────────────────────


class TestPerformanceModules:
    """Tests for performance module structure."""

    def test_performance_directory_exists(self):
        perf_dir = Path(__file__).parent.parent / "performance"
        assert perf_dir.exists()

    def test_key_modules_exist(self):
        perf_dir = Path(__file__).parent.parent / "performance"
        required = [
            "benchmark_suite.py",
            "stress_framework.py",
            "failure_recovery.py",
            "production_limits.py",
            "optimized_cache.py",
            "connection_pool.py",
            "database_optimizer.py",
            "profiler.py",
        ]
        for module in required:
            assert (perf_dir / module).exists(), f"Module {module} not found"

    def test_optimized_engine_exists(self):
        engine = Path(__file__).parent.parent / "database" / "optimized_engine.py"
        assert engine.exists()
