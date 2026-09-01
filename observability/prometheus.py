"""
Prometheus Metrics — Exposition format and registry.

Provides a Prometheus-compatible metrics registry that can serve
/metrics endpoint content without requiring the prometheus_client library.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict
from typing import Any

from observability.interfaces import MetricKind, MetricPoint

logger = logging.getLogger("nyra.observability.prometheus")


class PrometheusMetric:
    """Single Prometheus metric with labels."""

    def __init__(
        self,
        name: str,
        kind: MetricKind | str,
        help_text: str = "",
        label_names: list[str] | None = None,
    ) -> None:
        self.name = name
        if isinstance(kind, str):
            kind_map = {"counter": MetricKind.COUNTER, "gauge": MetricKind.GAUGE,
                        "histogram": MetricKind.HISTOGRAM, "summary": MetricKind.SUMMARY}
            self.kind = kind_map.get(kind, MetricKind.COUNTER)
        else:
            self.kind = kind
        self.help_text = help_text
        self.label_names = label_names or []
        self._values: dict[tuple[str, ...], float] = {}
        self._created = time.time()

    def _label_key(self, labels: dict[str, str]) -> tuple[str, ...]:
        return tuple(labels.get(n, "") for n in self.label_names)

    def set(self, value: float, labels: dict[str, str] | None = None) -> None:
        key = self._label_key(labels or {})
        self._values[key] = value

    def inc(self, value: float = 1.0, labels: dict[str, str] | None = None) -> None:
        key = self._label_key(labels or {})
        self._values[key] = self._values.get(key, 0.0) + value

    def dec(self, value: float = 1.0, labels: dict[str, str] | None = None) -> None:
        self.inc(-value, labels)

    def observe(self, value: float, labels: dict[str, str] | None = None) -> None:
        key = self._label_key(labels or {})
        self._values[key] = value

    def get_value(self, labels: dict[str, str] | None = None) -> float:
        key = self._label_key(labels or {})
        return self._values.get(key, 0.0)

    def to_prometheus(self) -> str:
        lines = []
        if self.help_text:
            lines.append(f"# HELP {self.name} {self.help_text}")
        lines.append(f"# TYPE {self.name} {self.kind.name.lower()}")

        for label_values, value in self._values.items():
            if self.label_names:
                label_str = ",".join(
                    f'{n}="{v}"' for n, v in zip(self.label_names, label_values)
                )
                lines.append(f"{self.name}{{{label_str}}} {value}")
            else:
                lines.append(f"{self.name} {value}")
        return "\n".join(lines)


class PrometheusRegistry:
    """Thread-safe Prometheus metrics registry."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._metrics: dict[str, PrometheusMetric] = {}
        self._created = time.time()

    def counter(
        self,
        name: str,
        help_text: str = "",
        label_names: list[str] | None = None,
    ) -> PrometheusMetric:
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = PrometheusMetric(
                    name, MetricKind.COUNTER, help_text, label_names
                )
            return self._metrics[name]

    def gauge(
        self,
        name: str,
        help_text: str = "",
        label_names: list[str] | None = None,
    ) -> PrometheusMetric:
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = PrometheusMetric(
                    name, MetricKind.GAUGE, help_text, label_names
                )
            return self._metrics[name]

    def histogram(
        self,
        name: str,
        help_text: str = "",
        label_names: list[str] | None = None,
    ) -> PrometheusMetric:
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = PrometheusMetric(
                    name, MetricKind.HISTOGRAM, help_text, label_names
                )
            return self._metrics[name]

    def get_metric(self, name: str) -> PrometheusMetric | None:
        return self._metrics.get(name)

    def render(self) -> str:
        lines = []
        with self._lock:
            metrics = list(self._metrics.values())
        for metric in metrics:
            rendered = metric.to_prometheus()
            if rendered:
                lines.append(rendered)
        lines.append("")
        return "\n".join(lines)

    def get_metric_names(self) -> list[str]:
        with self._lock:
            return list(self._metrics.keys())

    def get_metric_count(self) -> int:
        with self._lock:
            return len(self._metrics)

    def clear(self) -> None:
        with self._lock:
            self._metrics.clear()

    def reset(self) -> None:
        self.clear()
        self._created = time.time()

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._created
