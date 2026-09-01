"""
Diagnostics — System diagnostics endpoint data.

Provides memory, threads, cache, sessions, websockets, modules, version, uptime.
"""

from __future__ import annotations

import asyncio
import logging
import platform
import sys
import time
from typing import Any

from observability.system_metrics import SystemMetricsCollector

logger = logging.getLogger("nyra.observability.diagnostics")


class DiagnosticsCollector:
    """Collects comprehensive system diagnostics."""

    def __init__(self) -> None:
        self._system = SystemMetricsCollector()
        self._registered_modules: dict[str, dict[str, Any]] = {}
        self._websocket_sessions: dict[str, Any] = {}
        self._voice_sessions: dict[str, Any] = {}
        self._active_requests: dict[str, Any] = {}

    def register_module(self, name: str, info: dict[str, Any]) -> None:
        """Register a module with its status info."""
        self._registered_modules[name] = info

    def set_websocket_sessions(self, sessions: dict[str, Any]) -> None:
        """Update WebSocket session info."""
        self._websocket_sessions = sessions

    def set_voice_sessions(self, sessions: dict[str, Any]) -> None:
        """Update voice session info."""
        self._voice_sessions = sessions

    def set_active_requests(self, requests: dict[str, Any]) -> None:
        """Update active request info."""
        self._active_requests = requests

    async def collect(self) -> dict[str, Any]:
        """Collect all diagnostic information."""
        sys_metrics = self._system.get_all_metrics()
        os_info = self._system.get_os_info()

        diagnostics: dict[str, Any] = {
            "timestamp": time.time(),
            "version": self._get_version(),
            "uptime_seconds": round(self._system.get_process_uptime(), 2),
            "python": os_info,
            "system": sys_metrics,
            "modules": self._registered_modules,
            "websocket_sessions": {
                "count": len(self._websocket_sessions),
                "sessions": list(self._websocket_sessions.keys()),
            },
            "voice_sessions": {
                "count": len(self._voice_sessions),
                "sessions": list(self._voice_sessions.keys()),
            },
            "active_requests": {
                "count": len(self._active_requests),
                "endpoints": list(self._active_requests.keys()),
            },
            "threads": self._get_thread_info(),
            "memory": sys_metrics.get("memory", {}),
            "cache": await self._get_cache_info(),
            "database": await self._get_database_info(),
        }

        return diagnostics

    def _get_version(self) -> str:
        """Get application version."""
        try:
            from config.settings import get_settings
            return get_settings().APP_VERSION
        except Exception:
            return "unknown"

    def _get_thread_info(self) -> dict[str, Any]:
        """Get thread information."""
        import threading
        threads = threading.enumerate()
        return {
            "total": len(threads),
            "daemon": sum(1 for t in threads if t.daemon),
            "names": [t.name for t in threads[:20]],
        }

    async def _get_cache_info(self) -> dict[str, Any]:
        """Get cache service info."""
        try:
            from services.cache_service import CacheService
            return {
                "status": "available",
                "type": "redis" if True else "memory",
            }
        except Exception:
            return {"status": "unknown"}

    async def _get_database_info(self) -> dict[str, Any]:
        """Get database info."""
        try:
            from sqlalchemy import text
            from database.engine import async_session_factory
            async with async_session_factory() as session:
                result = await session.execute(text("SELECT 1"))
                return {"status": "connected", "latency_ms": 0}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}
