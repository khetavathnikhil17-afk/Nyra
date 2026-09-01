"""
Load Testing — Realistic load simulation.

Ramp-up, steady state, and cool-down phases with
configurable user behavior patterns.
"""

from __future__ import annotations

import asyncio
import logging
import random
import statistics
import time
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import LoadTestPhase, LoadTestResult

logger = logging.getLogger("nyra.performance.load_test")


class LoadTestSuite:
    """Realistic load testing with phased execution."""

    def __init__(self) -> None:
        self._results: list[LoadTestResult] = []

    async def run_load_test(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        phases: list[dict[str, Any]] | None = None,
    ) -> list[LoadTestResult]:
        kwargs = kwargs or {}
        default_phases = phases or [
            {"phase": LoadTestPhase.WARMUP, "concurrency": 5, "duration": 5, "rps": 10},
            {"phase": LoadTestPhase.RAMP_UP, "concurrency": 50, "duration": 10, "rps": 50},
            {"phase": LoadTestPhase.STEADY, "concurrency": 100, "duration": 20, "rps": 100},
            {"phase": LoadTestPhase.COOLDOWN, "concurrency": 10, "duration": 5, "rps": 10},
        ]

        results = []
        for phase_config in default_phases:
            result = await self._run_phase(
                name, func, args, kwargs, phase_config
            )
            results.append(result)
            self._results.append(result)
        return results

    async def _run_phase(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        args: tuple,
        kwargs: dict[str, Any],
        phase_config: dict[str, Any],
    ) -> LoadTestResult:
        phase = phase_config["phase"]
        concurrency = phase_config.get("concurrency", 10)
        duration = phase_config.get("duration", 10)
        target_rps = phase_config.get("rps", 50)

        latencies: list[float] = []
        errors = 0
        total = 0
        stop = asyncio.Event()
        semaphore = asyncio.Semaphore(concurrency)

        interval = 1.0 / target_rps if target_rps > 0 else 0.01

        async def _user():
            nonlocal errors, total
            while not stop.is_set():
                async with semaphore:
                    start = time.monotonic()
                    try:
                        await func(*args, **kwargs)
                    except Exception:
                        errors += 1
                        total += 1
                        continue
                    elapsed = (time.monotonic() - start) * 1000
                    latencies.append(elapsed)
                    total += 1
                await asyncio.sleep(interval)

        overall_start = time.monotonic()
        user_tasks = [asyncio.ensure_future(_user()) for _ in range(concurrency)]
        await asyncio.sleep(duration)
        stop.set()
        await asyncio.gather(*user_tasks, return_exceptions=True)
        actual_duration = time.monotonic() - overall_start

        return self._build_result(
            phase, latencies, errors, total, actual_duration, concurrency
        )

    async def run_sustained_load(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        concurrency: int = 50,
        duration_seconds: float = 60.0,
        target_rps: float | None = None,
    ) -> LoadTestResult:
        kwargs = kwargs or {}
        latencies: list[float] = []
        errors = 0
        total = 0
        stop = asyncio.Event()

        interval = 1.0 / target_rps if target_rps else 0.01

        async def _user():
            nonlocal errors, total
            while not stop.is_set():
                start = time.monotonic()
                try:
                    await func(*args, **kwargs)
                except Exception:
                    errors += 1
                    total += 1
                    continue
                elapsed = (time.monotonic() - start) * 1000
                latencies.append(elapsed)
                total += 1
                await asyncio.sleep(interval)

        overall_start = time.monotonic()
        user_tasks = [asyncio.ensure_future(_user()) for _ in range(concurrency)]
        await asyncio.sleep(duration_seconds)
        stop.set()
        await asyncio.gather(*user_tasks, return_exceptions=True)
        actual_duration = time.monotonic() - overall_start

        result = self._build_result(
            LoadTestPhase.STEADY,
            latencies,
            errors,
            total,
            actual_duration,
            concurrency,
        )
        self._results.append(result)
        return result

    def _build_result(
        self,
        phase: LoadTestPhase,
        latencies: list[float],
        errors: int,
        total: int,
        duration: float,
        concurrency: int,
    ) -> LoadTestResult:
        sorted_lat = sorted(latencies) if latencies else [0]
        n = len(sorted_lat)
        return LoadTestResult(
            phase=phase,
            duration_seconds=duration,
            total_requests=total,
            successful_requests=total - errors,
            failed_requests=errors,
            avg_latency_ms=statistics.mean(latencies) if latencies else 0,
            p50_latency_ms=sorted_lat[n // 2] if n > 0 else 0,
            p90_latency_ms=sorted_lat[int(n * 0.9)] if n > 1 else sorted_lat[-1],
            p95_latency_ms=sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
            p99_latency_ms=sorted_lat[min(int(n * 0.99), n - 1)] if n > 0 else 0,
            max_latency_ms=sorted_lat[-1] if sorted_lat else 0,
            requests_per_second=total / duration if duration > 0 else 0,
            concurrent_users=concurrency,
            error_rate=errors / total if total > 0 else 0,
        )

    def get_all_results(self) -> list[LoadTestResult]:
        return self._results

    def generate_summary(self) -> dict[str, Any]:
        if not self._results:
            return {"total_phases": 0}
        all_latencies = []
        total_requests = 0
        total_errors = 0
        for r in self._results:
            total_requests += r.total_requests
            total_errors += r.failed_requests
        return {
            "total_phases": len(self._results),
            "total_requests": total_requests,
            "total_errors": total_errors,
            "overall_error_rate": total_errors / total_requests if total_requests > 0 else 0,
            "phases": [
                {
                    "phase": r.phase.name,
                    "concurrency": r.concurrent_users,
                    "rps": r.requests_per_second,
                    "avg_latency_ms": r.avg_latency_ms,
                    "error_rate": r.error_rate,
                }
                for r in self._results
            ],
        }

    def reset(self) -> None:
        self._results.clear()
