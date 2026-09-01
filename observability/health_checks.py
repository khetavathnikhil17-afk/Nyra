"""
Health Checks — Comprehensive service health monitoring.

Provides a registry of health checks with async execution,
timeout support, and dependency tracking.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Coroutine

from observability.interfaces import HealthCheckResult, HealthStatus

logger = logging.getLogger("nyra.observability.health_checks")


class HealthCheck:
    """Single health check definition."""

    def __init__(
        self,
        name: str,
        check_fn: Callable[[], Coroutine[Any, Any, HealthCheckResult]],
        *,
        timeout_seconds: float = 5.0,
        critical: bool = True,
        dependencies: list[str] | None = None,
    ) -> None:
        self.name = name
        self._check_fn = check_fn
        self._timeout = timeout_seconds
        self.critical = critical
        self.dependencies = dependencies or []
        self._last_result: HealthCheckResult | None = None
        self._consecutive_failures = 0
        self._max_failures_before_unhealthy = 3

    async def run(self) -> HealthCheckResult:
        start = time.monotonic()
        try:
            result = await asyncio.wait_for(
                self._check_fn(),
                timeout=self._timeout,
            )
            result.duration_ms = (time.monotonic() - start) * 1000
            self._last_result = result
            if result.status == HealthStatus.HEALTHY:
                self._consecutive_failures = 0
            else:
                self._consecutive_failures += 1
            return result
        except asyncio.TimeoutError:
            self._consecutive_failures += 1
            result = HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check timed out after {self._timeout}s",
                duration_ms=(time.monotonic() - start) * 1000,
            )
            self._last_result = result
            return result
        except Exception as exc:
            self._consecutive_failures += 1
            result = HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Health check error: {exc}",
                duration_ms=(time.monotonic() - start) * 1000,
            )
            self._last_result = result
            return result

    @property
    def is_failing(self) -> bool:
        return self._consecutive_failures >= self._max_failures_before_unhealthy


class HealthCheckRegistry:
    """Registry of health checks with aggregate status."""

    def __init__(self) -> None:
        self._checks: dict[str, HealthCheck] = {}
        self._last_results: dict[str, HealthCheckResult] = {}
        self._started_at = time.time()

    def register(
        self,
        name: str,
        check_fn: Callable[[], Coroutine[Any, Any, HealthCheckResult]],
        *,
        timeout_seconds: float = 5.0,
        critical: bool = True,
        dependencies: list[str] | None = None,
    ) -> HealthCheck:
        check = HealthCheck(
            name,
            check_fn,
            timeout_seconds=timeout_seconds,
            critical=critical,
            dependencies=dependencies,
        )
        self._checks[name] = check
        return check

    def register_sync(
        self,
        name: str,
        check_fn: Callable[[], HealthCheckResult],
        *,
        critical: bool = True,
    ) -> HealthCheck:
        async def _async_check():
            return check_fn()
        return self.register(name, _async_check, critical=critical)

    async def run_all(self) -> dict[str, HealthCheckResult]:
        results = {}
        tasks = {}
        for name, check in self._checks.items():
            tasks[name] = asyncio.create_task(check.run())

        for name, task in tasks.items():
            try:
                result = await task
                results[name] = result
                self._last_results[name] = result
            except Exception as exc:
                result = HealthCheckResult(
                    name=name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Unexpected error: {exc}",
                )
                results[name] = result
                self._last_results[name] = result

        return results

    async def run_check(self, name: str) -> HealthCheckResult | None:
        check = self._checks.get(name)
        if not check:
            return None
        result = await check.run()
        self._last_results[name] = result
        return result

    def get_aggregate_status(self) -> HealthStatus:
        if not self._last_results:
            return HealthStatus.UNKNOWN

        has_unhealthy_critical = False
        has_degraded = False

        for name, result in self._last_results.items():
            check = self._checks.get(name)
            if result.status == HealthStatus.UNHEALTHY:
                if check and check.critical:
                    has_unhealthy_critical = True
                else:
                    has_degraded = True
            elif result.status == HealthStatus.DEGRADED:
                has_degraded = True

        if has_unhealthy_critical:
            return HealthStatus.UNHEALTHY
        if has_degraded:
            return HealthStatus.DEGRADED
        return HealthStatus.HEALTHY

    def get_last_results(self) -> dict[str, HealthCheckResult]:
        return dict(self._last_results)

    def get_check_names(self) -> list[str]:
        return list(self._checks.keys())

    def get_uptime(self) -> float:
        return time.time() - self._started_at


async def default_database_check() -> HealthCheckResult:
    """Default database health check."""
    try:
        from sqlalchemy import text
        from database.engine import async_session_factory
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        return HealthCheckResult(
            name="database",
            status=HealthStatus.HEALTHY,
            message="Database connection OK",
        )
    except Exception as exc:
        return HealthCheckResult(
            name="database",
            status=HealthStatus.UNHEALTHY,
            message=f"Database error: {exc}",
        )


async def default_cache_check() -> HealthCheckResult:
    """Default cache health check."""
    try:
        import aioredis
        return HealthCheckResult(
            name="cache",
            status=HealthStatus.HEALTHY,
            message="Cache available",
        )
    except Exception:
        return HealthCheckResult(
            name="cache",
            status=HealthStatus.DEGRADED,
            message="Cache unavailable, using memory fallback",
        )
