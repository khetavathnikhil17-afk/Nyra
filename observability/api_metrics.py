"""
API Metrics — Track HTTP request/response metrics.

Provides metrics for request rate, latency, status codes,
error rates, and per-endpoint statistics.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any

from observability.interfaces import APIRequestRecord, ErrorCategory

logger = logging.getLogger("nyra.observability.api_metrics")


def _normalize_path(path: str) -> str:
    """Normalize path by replacing IDs with placeholders."""
    path = re.sub(r"/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "/{uuid}", path)
    path = re.sub(r"/\d+", "/{id}", path)
    return path


class APIMetricsCollector:
    """Collect and aggregate API request metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[APIRequestRecord] = []
        self._max_records = 10000
        self._total_requests = 0
        self._total_errors = 0
        self._status_codes: dict[int, int] = {}
        self._by_endpoint: dict[str, dict[str, Any]] = {}
        self._by_method: dict[str, int] = {}
        self._by_status_class: dict[str, int] = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
        self._latencies: list[float] = []
        self._created_at = time.time()

    def record_request(
        self,
        method: str,
        path: str,
        status_code: int,
        latency_ms: float,
        *,
        request_size: int = 0,
        response_size: int = 0,
        user_id: str | None = None,
        trace_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> APIRequestRecord:
        normalized = _normalize_path(path)
        endpoint = f"{method} {normalized}"
        error_cat = _categorize_status(status_code)

        record = APIRequestRecord(
            method=method,
            path=path,
            status_code=status_code,
            latency_ms=latency_ms,
            request_size=request_size,
            response_size=response_size,
            user_id=user_id,
            trace_id=trace_id,
            timestamp=time.time(),
            error_category=error_cat,
            metadata=metadata or {},
        )

        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_records:
                self._records = self._records[-self._max_records // 2:]

            self._total_requests += 1
            self._latencies.append(latency_ms)
            if len(self._latencies) > 10000:
                self._latencies = self._latencies[-5000:]

            self._status_codes[status_code] = self._status_codes.get(status_code, 0) + 1
            self._by_method[method] = self._by_method.get(method, 0) + 1

            status_class = f"{status_code // 100}xx"
            self._by_status_class[status_class] = self._by_status_class.get(status_class, 0) + 1

            if status_code >= 400:
                self._total_errors += 1

            ep_stats = self._by_endpoint.setdefault(endpoint, {
                "count": 0,
                "total_latency_ms": 0.0,
                "errors": 0,
                "latencies": [],
                "min_latency": float("inf"),
                "max_latency": 0.0,
            })
            ep_stats["count"] += 1
            ep_stats["total_latency_ms"] += latency_ms
            ep_stats["min_latency"] = min(ep_stats["min_latency"], latency_ms)
            ep_stats["max_latency"] = max(ep_stats["max_latency"], latency_ms)
            if status_code >= 400:
                ep_stats["errors"] += 1
            ep_stats["latencies"].append(latency_ms)
            if len(ep_stats["latencies"]) > 1000:
                ep_stats["latencies"] = ep_stats["latencies"][-500:]

        return record

    def get_endpoint_stats(self, endpoint: str) -> dict[str, Any] | None:
        with self._lock:
            stats = self._by_endpoint.get(endpoint)
            if not stats:
                return None
            latencies = sorted(stats["latencies"])
            n = len(latencies)
            return {
                "endpoint": endpoint,
                "count": stats["count"],
                "avg_latency_ms": (
                    stats["total_latency_ms"] / stats["count"]
                    if stats["count"] > 0 else 0.0
                ),
                "min_latency_ms": stats["min_latency"] if stats["min_latency"] != float("inf") else 0.0,
                "max_latency_ms": stats["max_latency"],
                "p50_latency_ms": latencies[int(n * 0.5)] if n > 0 else 0.0,
                "p95_latency_ms": latencies[int(n * 0.95)] if n > 1 else latencies[-1] if n > 0 else 0.0,
                "error_rate": (
                    stats["errors"] / stats["count"]
                    if stats["count"] > 0 else 0.0
                ),
                "error_count": stats["errors"],
            }

    def get_all_endpoint_stats(self) -> list[dict[str, Any]]:
        with self._lock:
            endpoints = list(self._by_endpoint.keys())
        return [self.get_endpoint_stats(ep) or {} for ep in endpoints]

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            latencies = list(self._latencies)
            status_codes = dict(self._status_codes)
            by_method = dict(self._by_method)
            by_status = dict(self._by_status_class)

        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        return {
            "total_requests": self._total_requests,
            "total_errors": self._total_errors,
            "error_rate": (
                self._total_errors / self._total_requests
                if self._total_requests > 0 else 0.0
            ),
            "avg_latency_ms": round(avg_latency, 2),
            "requests_per_second": (
                self._total_requests / (time.time() - self._created_at)
                if self._created_at < time.time() else 0.0
            ),
            "status_codes": status_codes,
            "by_method": by_method,
            "by_status_class": by_status,
            "unique_endpoints": len(self._by_endpoint),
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

    def get_recent_errors(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            errors = [r for r in self._records if r.status_code >= 400]
        return [
            {
                "method": r.method,
                "path": r.path,
                "status_code": r.status_code,
                "latency_ms": r.latency_ms,
                "timestamp": r.timestamp,
                "category": r.error_category.name if r.error_category else None,
            }
            for r in errors[-limit:]
        ]

    def reset(self) -> None:
        with self._lock:
            self._records.clear()
            self._by_endpoint.clear()
            self._by_method.clear()
            self._by_status_class.clear()
            self._status_codes.clear()
            self._latencies.clear()
            self._total_requests = 0
            self._total_errors = 0
            self._created_at = time.time()


def _categorize_status(status_code: int) -> ErrorCategory | None:
    if status_code == 401:
        return ErrorCategory.AUTHENTICATION
    if status_code == 403:
        return ErrorCategory.AUTHORIZATION
    if status_code == 404:
        return ErrorCategory.NOT_FOUND
    if status_code == 429:
        return ErrorCategory.RATE_LIMIT
    if 400 <= status_code < 500:
        return ErrorCategory.VALIDATION
    if status_code >= 500:
        return ErrorCategory.INTERNAL
    return None
