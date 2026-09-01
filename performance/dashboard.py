"""
Performance Dashboard — Real-time metrics API.

Provides endpoints for monitoring performance metrics,
cache stats, connection pool health, and profiling results.
"""

from __future__ import annotations

import gc
import logging
import time
from typing import Any, Optional

from performance.interfaces import ProfilingSnapshot

logger = logging.getLogger("nyra.performance.dashboard")


class PerformanceDashboard:
    """Central dashboard aggregating all performance subsystems."""

    def __init__(self) -> None:
        self._snapshots: list[ProfilingSnapshot] = []
        self._alerts: list[dict[str, Any]] = []
        self._thresholds = {
            "latency_ms": 200.0,
            "error_rate": 0.01,
            "cache_hit_rate": 0.5,
            "cpu_percent": 80.0,
            "memory_percent": 85.0,
        }
        self._custom_metrics: dict[str, Any] = {}

    def record_snapshot(self, snapshot: ProfilingSnapshot) -> None:
        self._snapshots.append(snapshot)
        if len(self._snapshots) > 1000:
            self._snapshots = self._snapshots[-500:]
        self._check_thresholds(snapshot)

    def _check_thresholds(self, snapshot: ProfilingSnapshot) -> None:
        if snapshot.avg_latency_1m > self._thresholds["latency_ms"]:
            self._add_alert("high_latency", f"Avg latency {snapshot.avg_latency_1m:.1f}ms exceeds threshold")
        if snapshot.error_rate_1m > self._thresholds["error_rate"]:
            self._add_alert("high_error_rate", f"Error rate {snapshot.error_rate_1m:.2%} exceeds threshold")
        if snapshot.cpu_percent > self._thresholds["cpu_percent"]:
            self._add_alert("high_cpu", f"CPU {snapshot.cpu_percent:.1f}% exceeds threshold")
        if snapshot.memory_percent > self._thresholds["memory_percent"]:
            self._add_alert("high_memory", f"Memory {snapshot.memory_percent:.1f}% exceeds threshold")

    def _add_alert(self, alert_type: str, message: str) -> None:
        alert = {
            "type": alert_type,
            "message": message,
            "timestamp": time.time(),
        }
        self._alerts.append(alert)
        if len(self._alerts) > 200:
            self._alerts = self._alerts[-100:]

    def set_threshold(self, metric: str, value: float) -> None:
        self._thresholds[metric] = value

    def get_dashboard_data(
        self,
        *,
        cache_stats: dict[str, Any] | None = None,
        pool_stats: dict[str, Any] | None = None,
        profiler_summary: dict[str, Any] | None = None,
        worker_stats: dict[str, Any] | None = None,
        ws_stats: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        latest = self._snapshots[-1] if self._snapshots else None
        return {
            "timestamp": time.time(),
            "current": {
                "cpu_percent": latest.cpu_percent if latest else 0,
                "memory_mb": latest.memory_mb if latest else 0,
                "memory_percent": latest.memory_percent if latest else 0,
                "active_tasks": latest.active_tasks if latest else 0,
                "open_connections": latest.open_connections if latest else 0,
                "request_rate_1m": latest.request_rate_1m if latest else 0,
                "avg_latency_1m": latest.avg_latency_1m if latest else 0,
                "error_rate_1m": latest.error_rate_1m if latest else 0,
                "cache_hit_rate": latest.cache_hit_rate if latest else 0,
            },
            "cache": cache_stats or {},
            "connection_pool": pool_stats or {},
            "profiler": profiler_summary or {},
            "workers": worker_stats or {},
            "websocket": ws_stats or {},
            "alerts": self._alerts[-20:],
            "thresholds": self._thresholds,
            "custom_metrics": self._custom_metrics,
            "system": self._get_system_info(),
        }

    def _get_system_info(self) -> dict[str, Any]:
        gc.collect()
        return {
            "gc_gen0": gc.get_count()[0],
            "gc_gen1": gc.get_count()[1],
            "gc_gen2": gc.get_count()[2],
            "tracked_objects": len(gc.get_objects()),
        }

    def record_custom_metric(self, name: str, value: Any) -> None:
        self._custom_metrics[name] = value

    def get_snapshots(self, limit: int = 100) -> list[dict[str, Any]]:
        return [
            {
                "timestamp": s.timestamp,
                "cpu_percent": s.cpu_percent,
                "memory_mb": s.memory_mb,
                "request_rate_1m": s.request_rate_1m,
                "avg_latency_1m": s.avg_latency_1m,
                "error_rate_1m": s.error_rate_1m,
                "cache_hit_rate": s.cache_hit_rate,
            }
            for s in self._snapshots[-limit:]
        ]

    def get_alerts(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._alerts[-limit:]

    def clear_alerts(self) -> None:
        self._alerts.clear()

    def health_check(self) -> dict[str, Any]:
        recent = self._snapshots[-1] if self._snapshots else None
        status = "healthy"
        issues = []
        if recent:
            if recent.avg_latency_1m > self._thresholds["latency_ms"]:
                status = "degraded"
                issues.append("high_latency")
            if recent.error_rate_1m > self._thresholds["error_rate"]:
                status = "unhealthy"
                issues.append("high_error_rate")
        return {
            "status": status,
            "issues": issues,
            "snapshots_count": len(self._snapshots),
            "alerts_count": len(self._alerts),
        }
