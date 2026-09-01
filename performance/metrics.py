"""
Metrics Collection — In-process metrics with histogram support.

Thread-safe counters, gauges, histograms, and timers.
Supports labels, percentiles, and snapshot export.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections import defaultdict
from typing import Any, Optional

from performance.interfaces import MetricSnapshot, MetricType

logger = logging.getLogger("nyra.performance.metrics")


class MetricsCollectorService:
    """Thread-safe in-process metrics collector."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, float] = defaultdict(float)
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, list[float]] = defaultdict(list)
        self._timers: dict[str, list[float]] = defaultdict(list)
        self._labels: dict[str, dict[str, str]] = {}
        self._created_at = time.time()

    def record_counter(
        self,
        name: str,
        value: float,
        labels: dict[str, str] | None = None,
    ) -> None:
        with self._lock:
            self._counters[name] += value
            if labels:
                self._labels[name] = labels

    def record_gauge(
        self,
        name: str,
        value: float,
        labels: dict[str, str] | None = None,
    ) -> None:
        with self._lock:
            self._gauges[name] = value
            if labels:
                self._labels[name] = labels

    def record_histogram(
        self,
        name: str,
        value: float,
        labels: dict[str, str] | None = None,
    ) -> None:
        with self._lock:
            self._histograms[name].append(value)
            if labels:
                self._labels[name] = labels

    def record_timer(
        self,
        name: str,
        duration_ms: float,
        labels: dict[str, str] | None = None,
    ) -> None:
        with self._lock:
            self._timers[name].append(duration_ms)
            if labels:
                self._labels[name] = labels

    def get_counter(self, name: str) -> float:
        with self._lock:
            return self._counters.get(name, 0.0)

    def get_gauge(self, name: str) -> float | None:
        with self._lock:
            return self._gauges.get(name)

    def get_histogram_values(self, name: str) -> list[float]:
        with self._lock:
            return list(self._histograms.get(name, []))

    def get_timer_values(self, name: str) -> list[float]:
        with self._lock:
            return list(self._timers.get(name, []))

    def get_snapshot(self, name: str) -> MetricSnapshot | None:
        with self._lock:
            labels = self._labels.get(name, {})
            if name in self._counters:
                return MetricSnapshot(
                    name=name,
                    metric_type=MetricType.COUNTER,
                    value=self._counters[name],
                    labels=labels,
                )
            if name in self._gauges:
                return MetricSnapshot(
                    name=name,
                    metric_type=MetricType.GAUGE,
                    value=self._gauges[name],
                    labels=labels,
                )
            if name in self._histograms:
                values = self._histograms[name]
                return MetricSnapshot(
                    name=name,
                    metric_type=MetricType.HISTOGRAM,
                    value=sum(values) / len(values) if values else 0.0,
                    labels=labels,
                    percentiles=_compute_percentiles(values),
                )
            if name in self._timers:
                values = self._timers[name]
                return MetricSnapshot(
                    name=name,
                    metric_type=MetricType.TIMER,
                    value=sum(values) / len(values) if values else 0.0,
                    labels=labels,
                    percentiles=_compute_percentiles(values),
                )
        return None

    def get_all_snapshots(self) -> list[MetricSnapshot]:
        with self._lock:
            all_names = (
                set(self._counters)
                | set(self._gauges)
                | set(self._histograms)
                | set(self._timers)
            )
        return [snap for name in all_names if (snap := self.get_snapshot(name)) is not None]

    def get_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "uptime_seconds": time.time() - self._created_at,
                "counter_count": len(self._counters),
                "gauge_count": len(self._gauges),
                "histogram_count": len(self._histograms),
                "timer_count": len(self._timers),
                "total_series": (
                    len(self._counters)
                    + len(self._gauges)
                    + len(self._histograms)
                    + len(self._timers)
                ),
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._histograms.clear()
            self._timers.clear()
            self._labels.clear()
            self._created_at = time.time()

    def increment(self, name: str, value: float = 1.0) -> None:
        self.record_counter(name, value)

    def decrement(self, name: str, value: float = 1.0) -> None:
        self.record_counter(name, -value)

    def set_gauge(self, name: str, value: float) -> None:
        self.record_gauge(name, value)

    def observe(self, name: str, value: float) -> None:
        self.record_histogram(name, value)


def _compute_percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    return {
        "p50": sorted_vals[int(n * 0.5)] if n > 0 else 0.0,
        "p90": sorted_vals[int(n * 0.9)] if n > 1 else sorted_vals[-1],
        "p95": sorted_vals[int(n * 0.95)] if n > 1 else sorted_vals[-1],
        "p99": sorted_vals[min(int(n * 0.99), n - 1)] if n > 0 else 0.0,
    }
