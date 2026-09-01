"""
Benchmarking Suite — API endpoint benchmarking.

Runs controlled benchmarks against endpoints with
configurable concurrency and duration.
"""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import BenchmarkReport, LoadTestPhase, LoadTestResult

logger = logging.getLogger("nyra.performance.benchmark")


class BenchmarkSuite:
    """Run benchmarks against API endpoints or functions."""

    def __init__(self) -> None:
        self._results: list[BenchmarkReport] = []
        self._endpoint_results: dict[str, list[float]] = {}

    async def benchmark_endpoint(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        iterations: int = 100,
        concurrency: int = 10,
        warmup_iterations: int = 10,
    ) -> dict[str, Any]:
        kwargs = kwargs or {}

        for _ in range(warmup_iterations):
            try:
                await func(*args, **kwargs)
            except Exception:
                pass

        latencies: list[float] = []
        errors = 0
        semaphore = asyncio.Semaphore(concurrency)

        async def _run_one():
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

        tasks = [_run_one() for _ in range(iterations)]
        overall_start = time.monotonic()
        await asyncio.gather(*tasks)
        overall_duration = time.monotonic() - overall_start

        if not latencies:
            return {
                "name": name,
                "iterations": iterations,
                "errors": errors,
                "success_rate": 0.0,
                "duration_seconds": overall_duration,
                "requests_per_second": 0.0,
                "latency": {
                    "min_ms": 0.0,
                    "max_ms": 0.0,
                    "avg_ms": 0.0,
                    "median_ms": 0.0,
                    "p90_ms": 0.0,
                    "p95_ms": 0.0,
                    "p99_ms": 0.0,
                    "stddev_ms": 0.0,
                },
            }

        sorted_lat = sorted(latencies)
        n = len(sorted_lat)
        result = {
            "name": name,
            "iterations": iterations,
            "errors": errors,
            "success_rate": (iterations - errors) / iterations,
            "duration_seconds": overall_duration,
            "requests_per_second": iterations / overall_duration if overall_duration > 0 else 0,
            "latency": {
                "min_ms": sorted_lat[0],
                "max_ms": sorted_lat[-1],
                "avg_ms": statistics.mean(latencies),
                "median_ms": sorted_lat[n // 2],
                "p90_ms": sorted_lat[int(n * 0.9)] if n > 1 else sorted_lat[-1],
                "p95_ms": sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
                "p99_ms": sorted_lat[min(int(n * 0.99), n - 1)],
                "stddev_ms": statistics.stdev(latencies) if len(latencies) > 1 else 0.0,
            },
        }
        self._endpoint_results[name] = latencies
        return result

    async def benchmark_concurrency_levels(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        concurrency_levels: list[int] | None = None,
        iterations_per_level: int = 50,
    ) -> list[dict[str, Any]]:
        levels = concurrency_levels or [1, 5, 10, 25, 50, 100]
        results = []
        for level in levels:
            result = await self.benchmark_endpoint(
                f"{name}_c{level}",
                func,
                args=args,
                kwargs=kwargs or {},
                iterations=iterations_per_level,
                concurrency=level,
                warmup_iterations=5,
            )
            result["concurrency"] = level
            results.append(result)
        return results

    async def benchmark_throughput(
        self,
        name: str,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *,
        args: tuple = (),
        kwargs: dict[str, Any] | None = None,
        duration_seconds: float = 10.0,
        concurrency: int = 20,
    ) -> dict[str, Any]:
        kwargs = kwargs or {}
        count = 0
        errors = 0
        latencies: list[float] = []
        semaphore = asyncio.Semaphore(concurrency)
        stop_event = asyncio.Event()

        async def _worker():
            nonlocal count, errors
            while not stop_event.is_set():
                async with semaphore:
                    start = time.monotonic()
                    try:
                        await func(*args, **kwargs)
                    except Exception:
                        errors += 1
                        continue
                    elapsed = (time.monotonic() - start) * 1000
                    latencies.append(elapsed)
                    count += 1

        start_time = time.monotonic()
        worker_tasks = [asyncio.ensure_future(_worker()) for _ in range(concurrency)]
        await asyncio.sleep(duration_seconds)
        stop_event.set()
        await asyncio.gather(*worker_tasks, return_exceptions=True)
        actual_duration = time.monotonic() - start_time

        sorted_lat = sorted(latencies) if latencies else [0]
        n = len(sorted_lat)
        return {
            "name": name,
            "duration_seconds": actual_duration,
            "total_requests": count,
            "errors": errors,
            "requests_per_second": count / actual_duration if actual_duration > 0 else 0,
            "latency": {
                "avg_ms": statistics.mean(latencies) if latencies else 0,
                "p50_ms": sorted_lat[n // 2] if n > 0 else 0,
                "p90_ms": sorted_lat[int(n * 0.9)] if n > 1 else sorted_lat[-1],
                "p95_ms": sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
                "p99_ms": sorted_lat[min(int(n * 0.99), n - 1)] if n > 0 else 0,
            },
        }

    def generate_report(self, name: str) -> BenchmarkReport:
        report = BenchmarkReport(name=name)
        for endpoint, latencies in self._endpoint_results.items():
            sorted_lat = sorted(latencies)
            n = len(sorted_lat)
            result = LoadTestResult(
                phase=LoadTestPhase.STEADY,
                total_requests=n,
                avg_latency_ms=statistics.mean(latencies),
                p50_latency_ms=sorted_lat[n // 2] if n > 0 else 0,
                p90_latency_ms=sorted_lat[int(n * 0.9)] if n > 1 else sorted_lat[-1],
                p95_latency_ms=sorted_lat[int(n * 0.95)] if n > 1 else sorted_lat[-1],
                p99_latency_ms=sorted_lat[min(int(n * 0.99), n - 1)] if n > 0 else 0,
            )
            if result.avg_latency_ms > report.threshold_latency_ms:
                report.passed = False
            report.results.append(result)
        self._results.append(report)
        return report

    def get_all_results(self) -> list[dict[str, Any]]:
        return [
            {
                "endpoint": name,
                "iterations": len(latencies),
                "avg_ms": statistics.mean(latencies),
            }
            for name, latencies in self._endpoint_results.items()
        ]

    def reset(self) -> None:
        self._endpoint_results.clear()
