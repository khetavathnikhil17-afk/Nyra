"""
Metrics Collector — Central coordinator for all Prometheus metrics.

Aggregates API, system, AI, memory, tool, and database metrics
into a single Prometheus registry for /metrics exposition.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from observability.prometheus import PrometheusRegistry
from observability.system_metrics import SystemMetricsCollector

logger = logging.getLogger("nyra.observability.metrics_collector")


class MetricsCollector:
    """
    Central metrics collector that aggregates all subsystem metrics
    into a Prometheus registry.
    """

    def __init__(
        self,
        *,
        api_metrics: Any = None,
        ai_tracer: Any = None,
        memory_metrics: Any = None,
        tool_metrics: Any = None,
        database_metrics: Any = None,
        health_registry: Any = None,
    ) -> None:
        self._api_metrics = api_metrics
        self._ai_tracer = ai_tracer
        self._memory_metrics = memory_metrics
        self._tool_metrics = tool_metrics
        self._database_metrics = database_metrics
        self._health_registry = health_registry
        self._system = SystemMetricsCollector()
        self._registry = PrometheusRegistry()
        self._start_time = time.time()

        # WebSocket/voice session counters
        self._websocket_count = 0
        self._voice_session_count = 0

        self._init_metrics()

    def _init_metrics(self) -> None:
        """Initialize all Prometheus metrics."""
        # ─── API Metrics ───
        self._http_requests_total = self._registry.counter(
            "nyra_http_requests_total",
            "Total HTTP requests",
            label_names=["method", "endpoint", "status"],
        )
        self._http_request_duration = self._registry.histogram(
            "nyra_http_request_duration_seconds",
            "HTTP request duration in seconds",
            label_names=["method", "endpoint"],
        )
        self._http_requests_active = self._registry.gauge(
            "nyra_http_requests_active",
            "Currently active HTTP requests",
        )

        # ─── WebSocket/Voice ───
        self._websocket_sessions = self._registry.gauge(
            "nyra_websocket_sessions_total",
            "Active WebSocket sessions",
        )
        self._voice_sessions = self._registry.gauge(
            "nyra_voice_sessions_total",
            "Active voice sessions",
        )

        # ─── AI Pipeline Metrics ───
        self._ai_inference_duration = self._registry.histogram(
            "nyra_ai_inference_duration_seconds",
            "AI inference latency",
        )
        self._memory_retrieval_duration = self._registry.histogram(
            "nyra_memory_retrieval_duration_seconds",
            "Memory retrieval latency",
        )
        self._planner_duration = self._registry.histogram(
            "nyra_planner_duration_seconds",
            "Planner execution latency",
        )
        self._tool_execution_duration = self._registry.histogram(
            "nyra_tool_execution_duration_seconds",
            "Tool execution latency",
        )
        self._brain_pipeline_duration = self._registry.histogram(
            "nyra_brain_pipeline_duration_seconds",
            "Brain pipeline total latency",
        )

        # ─── Database Metrics ───
        self._db_query_duration = self._registry.histogram(
            "nyra_db_query_duration_seconds",
            "Database query latency",
        )
        self._db_connections_active = self._registry.gauge(
            "nyra_db_connections_active",
            "Active database connections",
        )

        # ─── Cache Metrics ───
        self._cache_hits = self._registry.counter(
            "nyra_cache_hits_total",
            "Cache hit count",
        )
        self._cache_misses = self._registry.counter(
            "nyra_cache_misses_total",
            "Cache miss count",
        )

        # ─── System Metrics ───
        self._process_uptime = self._registry.gauge(
            "nyra_process_uptime_seconds",
            "Process uptime in seconds",
        )
        self._process_memory_rss = self._registry.gauge(
            "nyra_process_memory_rss_bytes",
            "Process RSS memory in bytes",
        )
        self._process_threads = self._registry.gauge(
            "nyra_process_threads_total",
            "Process thread count",
        )
        self._cpu_usage = self._registry.gauge(
            "nyra_cpu_usage_percent",
            "CPU usage percentage",
        )

        # ─── Conversation Metrics ───
        self._conversations_total = self._registry.counter(
            "nyra_conversations_total",
            "Total conversations processed",
        )
        self._tokens_total = self._registry.counter(
            "nyra_tokens_total",
            "Total tokens used",
            label_names=["type"],
        )

    def record_request(
        self,
        method: str,
        endpoint: str,
        status: int,
        duration_s: float,
    ) -> None:
        """Record an HTTP request metric."""
        labels = {"method": method, "endpoint": endpoint, "status": str(status)}
        self._http_requests_total.inc(labels=labels)
        self._http_request_duration.observe(duration_s, labels={"method": method, "endpoint": endpoint})

    def inc_active_requests(self) -> None:
        """Increment active request count."""
        self._http_requests_active.inc()

    def dec_active_requests(self) -> None:
        """Decrement active request count."""
        self._http_requests_active.dec()

    def set_websocket_count(self, count: int) -> None:
        """Set active WebSocket session count."""
        self._websocket_sessions.set(float(count))
        self._websocket_count = count

    def set_voice_session_count(self, count: int) -> None:
        """Set active voice session count."""
        self._voice_sessions.set(float(count))
        self._voice_session_count = count

    def record_ai_inference(self, duration_s: float) -> None:
        """Record AI inference latency."""
        self._ai_inference_duration.observe(duration_s)

    def record_memory_retrieval(self, duration_s: float) -> None:
        """Record memory retrieval latency."""
        self._memory_retrieval_duration.observe(duration_s)

    def record_planner(self, duration_s: float) -> None:
        """Record planner latency."""
        self._planner_duration.observe(duration_s)

    def record_tool_execution(self, duration_s: float) -> None:
        """Record tool execution latency."""
        self._tool_execution_duration.observe(duration_s)

    def record_brain_pipeline(self, duration_s: float) -> None:
        """Record brain pipeline total latency."""
        self._brain_pipeline_duration.observe(duration_s)

    def record_db_query(self, duration_s: float) -> None:
        """Record database query latency."""
        self._db_query_duration.observe(duration_s)

    def set_db_connections(self, count: int) -> None:
        """Set active database connections."""
        self._db_connections_active.set(float(count))

    def record_cache_hit(self) -> None:
        """Record cache hit."""
        self._cache_hits.inc()

    def record_cache_miss(self) -> None:
        """Record cache miss."""
        self._cache_misses.inc()

    def record_conversation(self) -> None:
        """Record a conversation processed."""
        self._conversations_total.inc()

    def record_tokens(self, count: int, token_type: str = "total") -> None:
        """Record token usage."""
        self._tokens_total.inc(value=float(count), labels={"type": token_type})

    def update_system_metrics(self) -> None:
        """Update system-level metrics."""
        mem = self._system.get_memory_usage()
        cpu = self._system.get_cpu_usage()

        self._process_uptime.set(self._system.get_process_uptime())
        self._process_memory_rss.set(mem.get("rss_mb", 0) * 1024 * 1024)
        self._process_threads.set(float(self._system.get_thread_count()))
        self._cpu_usage.set(cpu.get("percent", 0.0))

    def render_metrics(self) -> str:
        """Render all metrics in Prometheus format."""
        self.update_system_metrics()
        return self._registry.render()

    def get_registry(self) -> PrometheusRegistry:
        """Get the underlying Prometheus registry."""
        return self._registry

    def get_dashboard_data(self) -> dict[str, Any]:
        """Get metrics data for performance dashboard."""
        self.update_system_metrics()

        api_stats = {}
        if self._api_metrics:
            api_stats = self._api_metrics.get_stats()

        return {
            "timestamp": time.time(),
            "uptime_seconds": self._system.get_process_uptime(),
            "api": api_stats,
            "system": self._system.get_all_metrics(),
            "websocket_sessions": self._websocket_count,
            "voice_sessions": self._voice_session_count,
        }

    def get_stats(self) -> dict[str, Any]:
        """Get collector statistics."""
        return {
            "metrics_count": self._registry.get_metric_count(),
            "uptime_seconds": self._system.get_process_uptime(),
            "websocket_sessions": self._websocket_count,
            "voice_sessions": self._voice_session_count,
        }
