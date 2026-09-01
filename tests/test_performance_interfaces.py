"""Tests for performance.interfaces — enums, dataclasses, protocols."""

import time
from performance.interfaces import (
    CacheEntry,
    CacheStats,
    CacheTier,
    CacheStrategy,
    CompressionResult,
    CompressionType,
    ConnectionPoolStats,
    EvictionPolicy,
    HorizontalScalingConfig,
    LLMCacheConfig,
    LoadTestPhase,
    LoadTestResult,
    MetricSnapshot,
    MetricType,
    ProfilingSnapshot,
    ProfileMode,
    ProfileResult,
    QueryPlan,
    ScalingStrategy,
    SSEEvent,
    StreamingProtocol,
    TaskInfo,
    TaskPriority,
    TaskState,
    WorkerInfo,
    WorkerState,
    DatabasePoolStrategy,
)


class TestEnums:
    def test_cache_tier_values(self):
        assert CacheTier.MEMORY.value == 1
        assert CacheTier.REDIS.value == 2
        assert CacheTier.BOTH.value == 3

    def test_task_priority_ordering(self):
        assert TaskPriority.CRITICAL.value < TaskPriority.HIGH.value
        assert TaskPriority.HIGH.value < TaskPriority.NORMAL.value

    def test_task_state_values(self):
        assert TaskState.PENDING.name == "PENDING"
        assert TaskState.COMPLETED.name == "COMPLETED"

    def test_scaling_strategy_values(self):
        assert ScalingStrategy.FIXED.name == "FIXED"
        assert ScalingStrategy.AUTO.name == "AUTO"

    def test_compression_type_values(self):
        assert CompressionType.GZIP.name == "GZIP"
        assert CompressionType.BROTLI.name == "BROTLI"


class TestCacheEntry:
    def test_creation(self):
        entry = CacheEntry(key="k", value="v")
        assert entry.key == "k"
        assert entry.value == "v"
        assert entry.hit_count == 0

    def test_not_expired(self):
        entry = CacheEntry(key="k", value="v", expires_at=time.time() + 100)
        assert not entry.is_expired

    def test_expired(self):
        entry = CacheEntry(key="k", value="v", expires_at=time.time() - 1)
        assert entry.is_expired

    def test_age(self):
        entry = CacheEntry(key="k", value="v")
        assert entry.age_seconds >= 0


class TestCacheStats:
    def test_hit_rate_empty(self):
        stats = CacheStats()
        assert stats.l1_hit_rate == 0.0
        assert stats.overall_hit_rate == 0.0

    def test_hit_rate(self):
        stats = CacheStats(l1_hits=80, l1_misses=20)
        assert stats.l1_hit_rate == 0.8

    def test_l2_hit_rate(self):
        stats = CacheStats(l2_hits=50, l2_misses=50)
        assert stats.l2_hit_rate == 0.5


class TestConnectionPoolStats:
    def test_defaults(self):
        stats = ConnectionPoolStats()
        assert stats.total_connections == 0
        assert stats.pool_utilization == 0.0


class TestTaskInfo:
    def test_elapsed_not_started(self):
        task = TaskInfo(task_id="1", task_type="test")
        assert task.elapsed_ms == 0.0

    def test_elapsed(self):
        task = TaskInfo(task_id="1", task_type="test")
        task.started_at = time.time() - 1
        assert task.elapsed_ms > 0

    def test_wait_ms(self):
        import time
        task = TaskInfo(task_id="1", task_type="test")
        task.created_at = time.time() - 2
        task.started_at = 0
        assert task.wait_ms >= 1000


class TestProfileResult:
    def test_defaults(self):
        result = ProfileResult(operation="test", mode=ProfileMode.LIGHTWEIGHT)
        assert result.total_calls == 0
        assert result.avg_time_ms == 0.0


class TestLoadTestResult:
    def test_defaults(self):
        result = LoadTestResult(phase=LoadTestPhase.WARMUP)
        assert result.total_requests == 0
        assert result.error_rate == 0.0


class TestSSEEvent:
    def test_creation(self):
        event = SSEEvent(event="message", data="hello")
        assert event.event == "message"
        assert event.data == "hello"

    def test_defaults(self):
        event = SSEEvent()
        assert event.event == "message"
        assert event.data == ""


class TestCompressionResult:
    def test_ratio(self):
        result = CompressionResult(
            original_size=1000,
            compressed_size=500,
            compression_type=CompressionType.GZIP,
        )
        assert result.ratio == 0.5

    def test_zero_size(self):
        result = CompressionResult(
            original_size=0,
            compressed_size=0,
            compression_type=CompressionType.NONE,
        )
        assert result.ratio == 0.0


class TestHorizontalScalingConfig:
    def test_defaults(self):
        config = HorizontalScalingConfig()
        assert config.min_instances == 1
        assert config.max_instances == 10
        assert config.target_cpu_percent == 70.0


class TestLLMCacheConfig:
    def test_defaults(self):
        config = LLMCacheConfig()
        assert config.enabled is True
        assert config.ttl_seconds == 3600


class TestMetricSnapshot:
    def test_creation(self):
        snap = MetricSnapshot(
            name="test",
            metric_type=MetricType.COUNTER,
            value=42.0,
        )
        assert snap.name == "test"
        assert snap.value == 42.0
