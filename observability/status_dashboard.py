"""
Status Dashboard — Status page data provider.

Aggregates all health checks, metrics, and incidents
into a public status page format.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from observability.health_checks import HealthCheckRegistry
from observability.interfaces import HealthCheckResult, HealthStatus, StatusPageData

logger = logging.getLogger("nyra.observability.status_dashboard")


class StatusDashboard:
    """Provide status page data from health checks and metrics."""

    def __init__(
        self,
        health_registry: HealthCheckRegistry,
        *,
        version: str = "0.1.0",
    ) -> None:
        self._health = health_registry
        self._version = version
        self._incident: str | None = None
        self._maintenance_windows: list[dict[str, Any]] = []
        self._historical_uptime: list[dict[str, Any]] = []
        self._max_history = 1440  # 24h at 1-min intervals

    def get_status(self) -> StatusPageData:
        components = self._health.get_last_results()
        status = self._health.get_aggregate_status()
        return StatusPageData(
            status=status,
            version=self._version,
            uptime_seconds=self._health.get_uptime(),
            components=components,
            incident=self._incident,
        )

    def get_public_status(self) -> dict[str, Any]:
        page = self.get_status()
        return page.to_dict()

    def get_detailed_status(self) -> dict[str, Any]:
        page = self.get_status()
        components = self._health.get_last_results()
        return {
            "status": page.status.value,
            "version": page.version,
            "uptime_seconds": page.uptime_seconds,
            "components": {
                name: {
                    "status": result.status.value,
                    "message": result.message,
                    "duration_ms": result.duration_ms,
                }
                for name, result in components.items()
            },
            "incident": page.incident,
            "maintenance_windows": self._maintenance_windows,
            "historical_uptime": self._historical_uptime[-24:],
        }

    def set_incident(self, message: str | None) -> None:
        self._incident = message

    def add_maintenance_window(
        self,
        start: float,
        end: float,
        description: str,
    ) -> None:
        self._maintenance_windows.append({
            "start": start,
            "end": end,
            "description": description,
        })

    def record_uptime_snapshot(self) -> None:
        status = self._health.get_aggregate_status()
        self._historical_uptime.append({
            "timestamp": time.time(),
            "status": status.value,
        })
        if len(self._historical_uptime) > self._max_history:
            self._historical_uptime = self._historical_uptime[-self._max_history:]

    def get_uptime_percentage(self, hours: float = 24.0) -> float:
        cutoff = time.time() - (hours * 3600)
        recent = [
            s for s in self._historical_uptime
            if s["timestamp"] >= cutoff
        ]
        if not recent:
            return 100.0
        healthy = sum(1 for s in recent if s["status"] == "healthy")
        return (healthy / len(recent)) * 100 if recent else 100.0
