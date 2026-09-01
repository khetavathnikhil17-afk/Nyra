"""
Stress Testing — Push systems to breaking point.

Configurable stress tests with resource monitoring
and failure analysis.
"""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import LoadTestPhase, LoadTestResult

logger = logging.getLogger("nyra.performance.stress_test")


class StressTestSuite:
    """Stress test endpoints to find breaking points."""

    def __init__(self) -> None:
        self._results: list[LoadTestResult] = []

    async def find_breaking_point(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        max_concurrency: int = 500,
        step_size: int = 10,
        requests_per_step: int = 50,
        error_threshold: float = 0.10,
    ) -> dict[str, Any]:
        kwargs = kwargs or {}
        breaking_point = None
        step_results = []

        for concurrency in range(step_size, max_concurrency + 1, step_size):
            result = await self._run_step(
                func, args, kwargs, concurrency, requests_per_step
            )
            step_results.append(result)
            error_rate = 1.0 - result["success_rate"]
            if error_rate > error_threshold:
                breaking_point = concurrency
                logger.info(
                    "Breaking point found at concurrency=%d (error_rate=%.2f)",
                    concurrency,
                    error_rate,
                )
                break

        return {
            "name": name,
            "breaking_point": breaking_point,
            "max_tested": max_concurrency,
            "steps": step_results,
        }

    async def sustained_stress(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        concurrency: int = 100,
        duration_seconds: float = 30.0,
    ) -> LoadTestResult:
        kwargs = kwargs or {}
        latencies: list[float] = []
        errors = 0
        total = 0
        semaphore = asyncio.Semaphore(concurrency)
        stop = asyncio.Event()

        async def _worker():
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

        overall_start = time.monotonic()
        worker_tasks = [asyncio.ensure_future(_worker()) for _ in range(min(concurrency, 200))]
        await asyncio.sleep(duration_seconds)
        stop.set()
        await asyncio.gather(*worker_tasks, return_exceptions=True)
        duration = time.monotonic() - overall_start

        result = self._build_result(
            LoadTestPhase.STRESS,
            latencies,
            errors,
            total,
            duration,
            concurrency,
        )
        self._results.append(result)
        return result

    async def burst_test(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        burst_size: int = 200,
        burst_count: int = 5,
        burst_delay: float = 2.0,
    ) -> dict[str, Any]:
        kwargs = kwargs or {}
        burst_results = []

        for i in range(burst_count):
            latencies: list[float] = []
            errors = 0
            semaphore = asyncio.Semaphore(burst_size)

            async def _burst_worker():
                nonlocal errors
                async with semaphore:
                    start = time.monotonic()
                    try:
                        await func(*args, **kwargs)
                    except Exception:
                        errors += 1
                        return
                    elapsed = (time.monotonic() - start) * 1000
                    latencies.append(elapsed)

            tasks = [_burst_worker() for _ in range(burst_size)]
            await asyncio.gather(*tasks)
            burst_results.append({
                "burst": i + 1,
                "size": burst_size,
                "errors": errors,
                "avg_ms": statistics.mean(latencies) if latencies else 0,
                "p95_ms": sorted(latencies)[int(len(latencies) * 0.95)] if len(latencies) > 1 else 0,
            })
            if i < burst_count - 1:
                await asyncio.sleep(burst_delay)

        return {"name": name, "bursts": burst_results}

    async def _run_step(
        self,
        func: Callable[..., Coroutine[Any, Any, Any]],
        args: tuple,
        kwargs: dict[str, Any],
        concurrency: int,
        requests: int,
    ) -> dict[str, Any]:
        latencies: list[float] = []
        errors = 0
        semaphore = asyncio.Semaphore(concurrency)

        async def _worker():
            nonlocal errors
            async with semaphore:
                start = time.monotonic()
                try:
                    await func(*args, **kwargs)
                except Exception:
                    errors += 1
                    return
                elapsed = (time.monotonic() - start) * 1000
                latencies.append(elapsed)

        start_time = time.monotonic()
        tasks = [_worker() for _ in range(requests)]
        await asyncio.gather(*tasks)
        duration = time.monotonic() - start_time

        sorted_lat = sorted(latencies) if latencies else [0]
        n = len(sorted_lat)
        return {
            "concurrency": concurrency,
            "requests": requests,
            "errors": errors,
            "success_rate": (requests - errors) / requests,
            "duration_seconds": duration,
            "rps": requests / duration if duration > 0 else 0,
            "avg_ms": statistics.mean(latencies) if latencies else 0,
            "p95_ms": sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
        }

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

    def get_results(self) -> list[LoadTestResult]:
        return self._results
