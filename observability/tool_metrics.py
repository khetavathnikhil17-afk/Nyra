"""
Tool Metrics — Track tool execution and performance.

Provides metrics for tool invocations, latency, success rates,
error categorization, and per-tool statistics.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from observability.interfaces import ToolInvocationRecord

logger = logging.getLogger("nyra.observability.tool_metrics")


class ToolMetricsCollector:
    """Collect and aggregate tool execution metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[ToolInvocationRecord] = []
        self._max_records = 10000
        self._total_invocations = 0
        self._total_successes = 0
        self._total_errors = 0
        self._total_cache_hits = 0
        self._by_tool: dict[str, dict[str, Any]] = {}
        self._by_error: dict[str, int] = {}
        self._created_at = time.time()

    def record_invocation(
        self,
        tool_name: str,
        invocation_id: str,
        *,
        arguments_hash: str = "",
        success: bool = True,
        latency_ms: float = 0.0,
        error: str | None = None,
        user_id: str | None = None,
        cached: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> ToolInvocationRecord:
        record = ToolInvocationRecord(
            tool_name=tool_name,
            invocation_id=invocation_id,
            arguments_hash=arguments_hash,
            success=success,
            latency_ms=latency_ms,
            error=error,
            timestamp=time.time(),
            user_id=user_id,
            cached=cached,
            metadata=metadata or {},
        )

        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_records:
                self._records = self._records[-self._max_records // 2:]

            self._total_invocations += 1
            if success:
                self._total_successes += 1
            else:
                self._total_errors += 1
            if cached:
                self._total_cache_hits += 1

            tool_stats = self._by_tool.setdefault(tool_name, {
                "invocations": 0,
                "successes": 0,
                "errors": 0,
                "total_latency_ms": 0.0,
                "cache_hits": 0,
                "latencies": [],
            })
            tool_stats["invocations"] += 1
            tool_stats["total_latency_ms"] += latency_ms
            if success:
                tool_stats["successes"] += 1
            else:
                tool_stats["errors"] += 1
            if cached:
                tool_stats["cache_hits"] += 1
            tool_stats["latencies"].append(latency_ms)
            if len(tool_stats["latencies"]) > 1000:
                tool_stats["latencies"] = tool_stats["latencies"][-500:]

            if error:
                error_type = type(error).__name__ if isinstance(error, Exception) else error.split(":")[0]
                self._by_error[error_type] = self._by_error.get(error_type, 0) + 1

        return record

    def get_records(self, limit: int = 100) -> list[ToolInvocationRecord]:
        with self._lock:
            return list(self._records[-limit:])

    def get_records_by_tool(self, tool_name: str, limit: int = 100) -> list[ToolInvocationRecord]:
        with self._lock:
            return [r for r in self._records if r.tool_name == tool_name][-limit:]

    def get_tool_stats(self, tool_name: str) -> dict[str, Any] | None:
        with self._lock:
            stats = self._by_tool.get(tool_name)
            if not stats:
                return None
            latencies = sorted(stats["latencies"])
            n = len(latencies)
            return {
                "tool_name": tool_name,
                "invocations": stats["invocations"],
                "success_rate": (
                    stats["successes"] / stats["invocations"]
                    if stats["invocations"] > 0 else 0.0
                ),
                "avg_latency_ms": (
                    stats["total_latency_ms"] / stats["invocations"]
                    if stats["invocations"] > 0 else 0.0
                ),
                "p50_latency_ms": latencies[int(n * 0.5)] if n > 0 else 0.0,
                "p95_latency_ms": latencies[int(n * 0.95)] if n > 1 else latencies[-1] if n > 0 else 0.0,
                "p99_latency_ms": latencies[min(int(n * 0.99), n - 1)] if n > 0 else 0.0,
                "cache_hit_rate": (
                    stats["cache_hits"] / stats["invocations"]
                    if stats["invocations"] > 0 else 0.0
                ),
                "error_count": stats["errors"],
            }

    def get_all_tool_stats(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            tool_names = list(self._by_tool.keys())
        return {name: self.get_tool_stats(name) or {} for name in tool_names}

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            tool_names = list(self._by_tool.keys())
            by_error = dict(self._by_error)

        return {
            "total_invocations": self._total_invocations,
            "total_successes": self._total_successes,
            "total_errors": self._total_errors,
            "total_cache_hits": self._total_cache_hits,
            "success_rate": (
                self._total_successes / self._total_invocations
                if self._total_invocations > 0 else 0.0
            ),
            "error_rate": (
                self._total_errors / self._total_invocations
                if self._total_invocations > 0 else 0.0
            ),
            "unique_tools": len(tool_names),
            "tool_names": tool_names,
            "errors_by_type": by_error,
            "uptime_seconds": time.time() - self._created_at,
        }

    def reset(self) -> None:
        with self._lock:
            self._records.clear()
            self._by_tool.clear()
            self._by_error.clear()
            self._total_invocations = 0
            self._total_successes = 0
            self._total_errors = 0
            self._total_cache_hits = 0
            self._created_at = time.time()
