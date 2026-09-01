"""
Performance & Optimization Framework for Nyra.

Provides production-grade performance infrastructure:
- Multi-tier caching (L1 memory + L2 Redis)
- Database connection pooling and query optimization
- Background task workers with priority queues
- Streaming responses (SSE/WebSocket)
- Response compression (Gzip/Brotli)
- API optimization (ETags, deduplication, batching)
- Horizontal scaling (service discovery, consistent hashing, auto-scaling)
- WebSocket optimization (rooms, heartbeat, buffering)
- LLM response caching
- Tool result caching
- Memory retrieval optimization
- Performance profiling and benchmarking
- Stress and load testing
- Real-time performance dashboard
"""

from performance.interfaces import (
    CacheTier,
    CacheStrategy,
    EvictionPolicy,
    CompressionType,
    WorkerState,
    TaskPriority,
    TaskState,
    ProfileMode,
    MetricType,
    ScalingStrategy,
    LoadTestPhase,
    StreamingProtocol,
    DatabasePoolStrategy,
    CacheEntry,
    CacheStats,
    MetricSnapshot,
    ConnectionPoolStats,
    QueryPlan,
    WorkerInfo,
    TaskInfo,
    ProfileResult,
    LoadTestResult,
    BenchmarkReport,
    SSEEvent,
    CompressionResult,
    HorizontalScalingConfig,
    LLMCacheConfig,
    ProfilingSnapshot,
)
from performance.metrics import MetricsCollectorService
from performance.cache_service import PerformanceCacheService, LRUMemoryCache
from performance.connection_pool import DatabaseConnectionPool
from performance.database_optimizer import DatabaseOptimizer
from performance.streaming import StreamingManager, SSEProducer
from performance.background_workers import BackgroundWorkerService, AsyncTaskQueue, WorkerPool
from performance.response_compression import ResponseCompressor
from performance.api_optimizer import APIOptimizer
from performance.horizontal_scaling import HorizontalScalingManager, ServiceRegistry
from performance.websocket_optimizer import WebSocketManager
from performance.llm_cache import LLMResponseCache
from performance.tool_cache import ToolResultCache
from performance.memory_optimizer import MemoryRetrievalOptimizer
from performance.profiler import PerformanceProfiler, profile_operation
from performance.benchmark import BenchmarkSuite
from performance.stress_test import StressTestSuite
from performance.load_test import LoadTestSuite
from performance.dashboard import PerformanceDashboard

__all__ = [
    # Enums
    "CacheTier", "CacheStrategy", "EvictionPolicy", "CompressionType",
    "WorkerState", "TaskPriority", "TaskState", "ProfileMode", "MetricType",
    "ScalingStrategy", "LoadTestPhase", "StreamingProtocol", "DatabasePoolStrategy",
    # Dataclasses
    "CacheEntry", "CacheStats", "MetricSnapshot", "ConnectionPoolStats",
    "QueryPlan", "WorkerInfo", "TaskInfo", "ProfileResult", "LoadTestResult",
    "BenchmarkReport", "SSEEvent", "CompressionResult", "HorizontalScalingConfig",
    "LLMCacheConfig", "ProfilingSnapshot",
    # Services
    "MetricsCollectorService", "PerformanceCacheService", "LRUMemoryCache",
    "DatabaseConnectionPool", "DatabaseOptimizer", "StreamingManager", "SSEProducer",
    "BackgroundWorkerService", "AsyncTaskQueue", "WorkerPool",
    "ResponseCompressor", "APIOptimizer", "HorizontalScalingManager",
    "ServiceRegistry", "WebSocketManager", "LLMResponseCache",
    "ToolResultCache", "MemoryRetrievalOptimizer", "PerformanceProfiler",
    "profile_operation", "BenchmarkSuite", "StressTestSuite",
    "LoadTestSuite", "PerformanceDashboard",
]
