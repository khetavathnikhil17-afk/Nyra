"""
Memory Metrics — Track memory system operations.

Provides metrics for memory searches, storage, retrieval latency,
cache hit rates, and memory lifecycle events.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from observability.interfaces import MemoryOperationRecord

logger = logging.getLogger("nyra.observability.memory_metrics")


class MemoryMetricsCollector:
    """Collect and aggregate memory operation metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[MemoryOperationRecord] = []
        self._max_records = 10000
        self._total_operations = 0
        self._total_searches = 0
        self._total_stores = 0
        self._total_deletes = 0
        self._total_cache_hits = 0
        self._total_cache_misses = 0
        self._total_errors = 0
        self._latencies: list[float] = []
        self._search_latencies: list[float] = []
        self._store_latencies: list[float] = []
        self._by_operation: dict[str, dict[str, Any]] = {}
        self._created_at = time.time()

    def record_operation(
        self,
        operation: str,
        duration_ms: float,
        *,
        success: bool = True,
        result_count: int = 0,
        cache_hit: bool = False,
        error: str | None = None,
        user_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryOperationRecord:
        record = MemoryOperationRecord(
            operation=operation,
            duration_ms=duration_ms,
            success=success,
            result_count=result_count,
            cache_hit=cache_hit,
            error=error,
            timestamp=time.time(),
            user_id=user_id,
            metadata=metadata or {},
        )

        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_records:
                self._records = self._records[-self._max_records // 2:]

            self._total_operations += 1
            self._latencies.append(duration_ms)

            if operation.startswith("search"):
                self._total_searches += 1
                self._search_latencies.append(duration_ms)
            elif operation.startswith("store") or operation.startswith("save"):
                self._total_stores += 1
                self._store_latencies.append(duration_ms)
            elif operation.startswith("delete"):
                self._total_deletes += 1

            if cache_hit:
                self._total_cache_hits += 1
            elif operation.startswith("search"):
                self._total_cache_misses += 1

            if not success:
                self._total_errors += 1

            op_stats = self._by_operation.setdefault(operation, {
                "count": 0, "total_ms": 0.0, "errors": 0, "cache_hits": 0,
            })
            op_stats["count"] += 1
            op_stats["total_ms"] += duration_ms
            if not success:
                op_stats["errors"] += 1
            if cache_hit:
                op_stats["cache_hits"] += 1

        return record

    def get_records(self, limit: int = 100) -> list[MemoryOperationRecord]:
        with self._lock:
            return list(self._records[-limit:])

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            latencies = list(self._latencies)
            search_lat = list(self._search_latencies)
            store_lat = list(self._store_latencies)

        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
        search_avg = sum(search_lat) / len(search_lat) if search_lat else 0.0
        store_avg = sum(store_lat) / len(store_lat) if store_lat else 0.0
        cache_total = self._total_cache_hits + self._total_cache_misses

        return {
            "total_operations": self._total_operations,
            "total_searches": self._total_searches,
            "total_stores": self._total_stores,
            "total_deletes": self._total_deletes,
            "total_errors": self._total_errors,
            "avg_latency_ms": round(avg_latency, 2),
            "search_avg_latency_ms": round(search_avg, 2),
            "store_avg_latency_ms": round(store_avg, 2),
            "cache_hit_rate": (
                self._total_cache_hits / cache_total
                if cache_total > 0 else 0.0
            ),
            "cache_hits": self._total_cache_hits,
            "cache_misses": self._total_cache_misses,
            "error_rate": (
                self._total_errors / self._total_operations
                if self._total_operations > 0 else 0.0
            ),
            "uptime_seconds": time.time() - self._created_at,
        }

    def get_percentiles(self) -> dict[str, float]:
        with self._lock:
            latencies = list(self._latencies)
        if not latencies:
            return {}
        sorted_lat = sorted(latencies)
        n = len(sorted_lat)
        return {
            "p50": sorted_lat[int(n * 0.5)],
            "p90": sorted_lat[int(n * 0.9)] if n > 1 else sorted_lat[-1],
            "p95": sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
            "p99": sorted_lat[min(int(n * 0.99), n - 1)] if n > 0 else 0.0,
        }

    def reset(self) -> None:
        with self._lock:
            self._records.clear()
            self._latencies.clear()
            self._search_latencies.clear()
            self._store_latencies.clear()
            self._by_operation.clear()
            self._total_operations = 0
            self._total_searches = 0
            self._total_stores = 0
            self._total_deletes = 0
            self._total_cache_hits = 0
            self._total_cache_misses = 0
            self._total_errors = 0
            self._created_at = time.time()
