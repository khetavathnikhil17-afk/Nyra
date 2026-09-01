"""
Database Metrics — Track query performance and connection pool health.

Provides metrics for query latency, connection pool utilization,
slow query detection, and per-operation statistics.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any

from observability.interfaces import DatabaseQueryRecord

logger = logging.getLogger("nyra.observability.database_metrics")


def _normalize_query(query: str) -> str:
    normalized = re.sub(r"'[^']*'", "?", query)
    normalized = re.sub(r"\b\d+\b", "?", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized[:200]


class DatabaseMetricsCollector:
    """Collect and aggregate database metrics."""

    def __init__(self, *, slow_query_threshold_ms: float = 200.0) -> None:
        self._lock = threading.Lock()
        self._slow_query_threshold = slow_query_threshold_ms
        self._records: list[DatabaseQueryRecord] = []
        self._max_records = 10000
        self._total_queries = 0
        self._total_errors = 0
        self._total_slow_queries = 0
        self._latencies: list[float] = []
        self._by_operation: dict[str, dict[str, Any]] = {}
        self._slow_queries: list[dict[str, Any]] = []
        self._normalized_queries: dict[str, int] = {}
        self._created_at = time.time()

    def record_query(
        self,
        query: str,
        duration_ms: float,
        *,
        success: bool = True,
        rows_affected: int = 0,
        error: str | None = None,
        connection_pool_wait_ms: float = 0.0,
        operation: str = "unknown",
    ) -> DatabaseQueryRecord:
        record = DatabaseQueryRecord(
            query=query,
            duration_ms=duration_ms,
            success=success,
            rows_affected=rows_affected,
            error=error,
            timestamp=time.time(),
            connection_pool_wait_ms=connection_pool_wait_ms,
            operation=operation,
        )

        normalized = _normalize_query(query)

        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_records:
                self._records = self._records[-self._max_records // 2:]

            self._total_queries += 1
            self._latencies.append(duration_ms)
            if len(self._latencies) > 10000:
                self._latencies = self._latencies[-5000:]

            if not success:
                self._total_errors += 1

            if duration_ms > self._slow_query_threshold:
                self._total_slow_queries += 1
                self._slow_queries.append({
                    "query": query[:200],
                    "duration_ms": duration_ms,
                    "timestamp": time.time(),
                })
                if len(self._slow_queries) > 200:
                    self._slow_queries = self._slow_queries[-100:]

            self._normalized_queries[normalized] = (
                self._normalized_queries.get(normalized, 0) + 1
            )

            op_stats = self._by_operation.setdefault(operation, {
                "count": 0,
                "total_ms": 0.0,
                "errors": 0,
                "slow": 0,
                "latencies": [],
            })
            op_stats["count"] += 1
            op_stats["total_ms"] += duration_ms
            if not success:
                op_stats["errors"] += 1
            if duration_ms > self._slow_query_threshold:
                op_stats["slow"] += 1
            op_stats["latencies"].append(duration_ms)
            if len(op_stats["latencies"]) > 1000:
                op_stats["latencies"] = op_stats["latencies"][-500:]

        return record

    def get_operation_stats(self, operation: str) -> dict[str, Any] | None:
        with self._lock:
            stats = self._by_operation.get(operation)
            if not stats:
                return None
            latencies = sorted(stats["latencies"])
            n = len(latencies)
            return {
                "operation": operation,
                "count": stats["count"],
                "avg_latency_ms": (
                    stats["total_ms"] / stats["count"]
                    if stats["count"] > 0 else 0.0
                ),
                "p50_latency_ms": latencies[int(n * 0.5)] if n > 0 else 0.0,
                "p95_latency_ms": latencies[int(n * 0.95)] if n > 1 else latencies[-1] if n > 0 else 0.0,
                "error_rate": (
                    stats["errors"] / stats["count"]
                    if stats["count"] > 0 else 0.0
                ),
                "slow_query_count": stats["slow"],
            }

    def get_slow_queries(self, limit: int = 20) -> list[dict[str, Any]]:
        return sorted(
            self._slow_queries,
            key=lambda q: q["duration_ms"],
            reverse=True,
        )[:limit]

    def get_top_queries(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            queries = dict(self._normalized_queries)
        sorted_queries = sorted(queries.items(), key=lambda x: x[1], reverse=True)
        return [
            {"query": q, "count": c}
            for q, c in sorted_queries[:limit]
        ]

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            latencies = list(self._latencies)

        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        return {
            "total_queries": self._total_queries,
            "total_errors": self._total_errors,
            "total_slow_queries": self._total_slow_queries,
            "avg_latency_ms": round(avg_latency, 2),
            "slow_query_rate": (
                self._total_slow_queries / self._total_queries
                if self._total_queries > 0 else 0.0
            ),
            "error_rate": (
                self._total_errors / self._total_queries
                if self._total_queries > 0 else 0.0
            ),
            "unique_query_patterns": len(self._normalized_queries),
            "uptime_seconds": time.time() - self._created_at,
        }

    def get_latency_percentiles(self) -> dict[str, float]:
        with self._lock:
            latencies = sorted(self._latencies)
        if not latencies:
            return {}
        n = len(latencies)
        return {
            "p50": latencies[int(n * 0.5)],
            "p90": latencies[int(n * 0.9)] if n > 1 else latencies[-1],
            "p95": latencies[int(n * 0.95)] if n > 1 else latencies[-1],
            "p99": latencies[min(int(n * 0.99), n - 1)] if n > 0 else 0.0,
        }

    def reset(self) -> None:
        with self._lock:
            self._records.clear()
            self._by_operation.clear()
            self._slow_queries.clear()
            self._normalized_queries.clear()
            self._latencies.clear()
            self._total_queries = 0
            self._total_errors = 0
            self._total_slow_queries = 0
            self._created_at = time.time()
