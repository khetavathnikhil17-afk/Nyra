"""
Performance & Optimization Interfaces — Enums, dataclasses, protocols.

Defines the contract for all performance subsystems:
metrics, caching, connection pooling, streaming, workers, profiling, etc.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Coroutine, Deque, Optional, Protocol, runtime_checkable


# ────────────────────────── Enums ──────────────────────────


class CacheTier(Enum):
    MEMORY = auto()
    REDIS = auto()
    BOTH = auto()


class CacheStrategy(Enum):
    WRITE_THROUGH = auto()
    WRITE_BACK = auto()
    WRITE_AROUND = auto()
    READ_THROUGH = auto()


class EvictionPolicy(Enum):
    LRU = auto()
    LFU = auto()
    TTL = auto()
    RANDOM = auto()


class CompressionType(Enum):
    GZIP = auto()
    BROTLI = auto()
    DEFLATE = auto()
    NONE = auto()


class WorkerState(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    STOPPED = auto()
    ERROR = auto()


class TaskPriority(Enum):
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3
    BACKGROUND = 4


class TaskState(Enum):
    PENDING = auto()
    QUEUED = auto()
    RUNNING = auto()
    COMPLETED = auto()
    FAILED = auto()
    CANCELLED = auto()
    RETRY = auto()


class ProfileMode(Enum):
    OFF = auto()
    LIGHTWEIGHT = auto()
    DETAILED = auto()
    FLAMEGRAPH = auto()


class MetricType(Enum):
    COUNTER = auto()
    GAUGE = auto()
    HISTOGRAM = auto()
    TIMER = auto()


class ScalingStrategy(Enum):
    FIXED = auto()
    AUTO = auto()
    REACTIVE = auto()


class LoadTestPhase(Enum):
    WARMUP = auto()
    RAMP_UP = auto()
    STEADY = auto()
    STRESS = auto()
    COOLDOWN = auto()


class StreamingProtocol(Enum):
    SSE = auto()
    WEBSOCKET = auto()
    HTTP_STREAM = auto()


class DatabasePoolStrategy(Enum):
    QUEUE = auto()
    LIFO = auto()
    ROUND_ROBIN = auto()


# ────────────────────────── Dataclasses ──────────────────────────


@dataclass
class CacheEntry:
    key: str
    value: Any
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0.0
    hit_count: int = 0
    size_bytes: int = 0
    tier: CacheTier = CacheTier.MEMORY
    tags: list[str] = field(default_factory=list)

    @property
    def is_expired(self) -> bool:
        return self.expires_at > 0 and time.time() > self.expires_at

    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at


@dataclass
class CacheStats:
    l1_hits: int = 0
    l1_misses: int = 0
    l2_hits: int = 0
    l2_misses: int = 0
    evictions: int = 0
    total_sets: int = 0
    total_deletes: int = 0
    total_size_bytes: int = 0
    entry_count: int = 0

    @property
    def l1_hit_rate(self) -> float:
        total = self.l1_hits + self.l1_misses
        return self.l1_hits / total if total > 0 else 0.0

    @property
    def l2_hit_rate(self) -> float:
        total = self.l2_hits + self.l2_misses
        return self.l2_hits / total if total > 0 else 0.0

    @property
    def overall_hit_rate(self) -> float:
        total = self.l1_hits + self.l1_misses
        return self.l1_hits / total if total > 0 else 0.0


@dataclass
class MetricSnapshot:
    name: str
    metric_type: MetricType
    value: float
    timestamp: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    percentiles: dict[str, float] = field(default_factory=dict)


@dataclass
class ConnectionPoolStats:
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    total_wait_time_ms: float = 0.0
    total_connections_created: int = 0
    total_connections_closed: int = 0
    pool_utilization: float = 0.0


@dataclass
class QueryPlan:
    query_text: str
    estimated_cost: float = 0.0
    uses_index: bool = False
    suggested_indexes: list[str] = field(default_factory=list)
    execution_time_ms: float = 0.0


@dataclass
class WorkerInfo:
    worker_id: str
    state: WorkerState = WorkerState.IDLE
    tasks_completed: int = 0
    tasks_failed: int = 0
    current_task: Optional[str] = None
    started_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    memory_usage_bytes: int = 0


@dataclass
class TaskInfo:
    task_id: str
    task_type: str
    state: TaskState = TaskState.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    payload: dict[str, Any] = field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    started_at: float = 0.0
    completed_at: float = 0.0
    retries: int = 0
    max_retries: int = 3
    timeout_seconds: float = 60.0

    @property
    def elapsed_ms(self) -> float:
        if self.started_at == 0:
            return 0.0
        end = self.completed_at if self.completed_at > 0 else time.time()
        return (end - self.started_at) * 1000

    @property
    def wait_ms(self) -> float:
        if self.started_at == 0:
            return (time.time() - self.created_at) * 1000
        return (self.started_at - self.created_at) * 1000


@dataclass
class ProfileResult:
    operation: str
    mode: ProfileMode
    total_calls: int = 0
    total_time_ms: float = 0.0
    avg_time_ms: float = 0.0
    min_time_ms: float = float("inf")
    max_time_ms: float = 0.0
    p50_ms: float = 0.0
    p90_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    call_times: Deque[float] = field(default_factory=deque)
    memory_delta_bytes: int = 0


@dataclass
class LoadTestResult:
    phase: LoadTestPhase
    duration_seconds: float = 0.0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p90_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    requests_per_second: float = 0.0
    concurrent_users: int = 0
    error_rate: float = 0.0
    throughput_mbps: float = 0.0


@dataclass
class BenchmarkReport:
    name: str
    timestamp: float = field(default_factory=time.time)
    results: list[LoadTestResult] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)
    passed: bool = True
    threshold_latency_ms: float = 200.0
    threshold_error_rate: float = 0.01


@dataclass
class SSEEvent:
    event: str = "message"
    data: str = ""
    id: Optional[str] = None
    retry: Optional[int] = None


@dataclass
class CompressionResult:
    original_size: int
    compressed_size: int
    compression_type: CompressionType
    ratio: float = 0.0

    def __post_init__(self) -> None:
        if self.original_size > 0:
            self.ratio = self.compressed_size / self.original_size


@dataclass
class HorizontalScalingConfig:
    strategy: ScalingStrategy = ScalingStrategy.FIXED
    min_instances: int = 1
    max_instances: int = 10
    target_cpu_percent: float = 70.0
    target_memory_percent: float = 80.0
    scale_up_cooldown_seconds: int = 60
    scale_down_cooldown_seconds: int = 300
    health_check_interval_seconds: int = 30


@dataclass
class LLMCacheConfig:
    enabled: bool = True
    ttl_seconds: int = 3600
    max_entries: int = 10000
    similarity_threshold: float = 0.95
    cache_system_prompts: bool = False
    hash_algorithm: str = "sha256"


@dataclass
class ProfilingSnapshot:
    timestamp: float = field(default_factory=time.time)
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    memory_percent: float = 0.0
    active_tasks: int = 0
    open_connections: int = 0
    request_rate_1m: float = 0.0
    avg_latency_1m: float = 0.0
    error_rate_1m: float = 0.0
    cache_hit_rate: float = 0.0
    gc_gen0: int = 0
    gc_gen1: int = 0
    gc_gen2: int = 0


# ────────────────────────── Protocols ──────────────────────────


@runtime_checkable
class MetricsCollector(Protocol):
    def record_counter(self, name: str, value: float, labels: dict[str, str] | None = None) -> None: ...
    def record_gauge(self, name: str, value: float, labels: dict[str, str] | None = None) -> None: ...
    def record_histogram(self, name: str, value: float, labels: dict[str, str] | None = None) -> None: ...
    def record_timer(self, name: str, duration_ms: float, labels: dict[str, str] | None = None) -> None: ...
    def get_snapshot(self, name: str) -> MetricSnapshot | None: ...
    def get_all_snapshots(self) -> list[MetricSnapshot]: ...


@runtime_checkable
class CacheBackend(Protocol):
    async def get(self, key: str) -> Any | None: ...
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None: ...
    async def delete(self, key: str) -> None: ...
    async def exists(self, key: str) -> bool: ...
    async def clear(self) -> None: ...
    async def get_many(self, keys: list[str]) -> dict[str, Any]: ...
    async def set_many(self, items: dict[str, Any], ttl: int | None = None) -> None: ...


@runtime_checkable
class ConnectionPool(Protocol):
    async def acquire(self) -> Any: ...
    async def release(self, conn: Any) -> None: ...
    async def get_stats(self) -> ConnectionPoolStats: ...
    async def health_check(self) -> bool: ...
    async def shutdown(self) -> None: ...


@runtime_checkable
class StreamProducer(Protocol):
    async def publish(self, event: SSEEvent) -> None: ...
    async def subscribe(self, client_id: str) -> Any: ...
    async def unsubscribe(self, client_id: str) -> None: ...
    async def get_active_clients(self) -> int: ...


@runtime_checkable
class TaskQueue(Protocol):
    async def enqueue(self, task: TaskInfo) -> str: ...
    async def dequeue(self) -> TaskInfo | None: ...
    async def cancel(self, task_id: str) -> bool: ...
    async def get_status(self, task_id: str) -> TaskState: ...
    async def get_queue_depth(self) -> int: ...


@runtime_checkable
class Worker(Protocol):
    @property
    def worker_id(self) -> str: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def execute(self, task: TaskInfo) -> Any: ...
    def get_info(self) -> WorkerInfo: ...


@runtime_checkable
class Profiler(Protocol):
    def start(self, operation: str) -> None: ...
    def stop(self, operation: str) -> float: ...
    def record(self, operation: str, duration_ms: float) -> None: ...
    def get_result(self, operation: str) -> ProfileResult | None: ...
    def get_all_results(self) -> list[ProfileResult]: ...
    def reset(self) -> None: ...
