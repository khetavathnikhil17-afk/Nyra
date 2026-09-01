"""
Benchmark Suite — Comprehensive performance benchmarking framework.

Measures AI latency, API latency, database latency, cache latency,
memory usage, CPU usage, throughput, and response sizes.
"""

from __future__ import annotations

import asyncio
import gc
import logging
import os
import statistics
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Optional

logger = logging.getLogger("nyra.performance.benchmark")


@dataclass
class BenchmarkResult:
    """Result of a single benchmark run."""
    name: str
    iterations: int
    total_time_ms: float
    avg_time_ms: float
    min_time_ms: float
    max_time_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    throughput_per_sec: float
    memory_before_mb: float
    memory_after_mb: float
    memory_delta_mb: float
    errors: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class BenchmarkSuite:
    """Collection of benchmark results."""
    name: str
    results: list[BenchmarkResult] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)
    environment: dict[str, Any] = field(default_factory=dict)

    def add_result(self, result: BenchmarkResult) -> None:
        self.results.append(result)

    def get_summary(self) -> dict[str, Any]:
        if not self.results:
            return {"total_benchmarks": 0}
        return {
            "total_benchmarks": len(self.results),
            "total_time_ms": sum(r.total_time_ms for r in self.results),
            "avg_latency_ms": statistics.mean(r.avg_time_ms for r in self.results),
            "slowest": max(self.results, key=lambda r: r.avg_time_ms).name,
            "fastest": min(self.results, key=lambda r: r.avg_time_ms).name,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "timestamp": self.timestamp,
            "environment": self.environment,
            "summary": self.get_summary(),
            "results": [
                {
                    "name": r.name,
                    "iterations": r.iterations,
                    "avg_time_ms": round(r.avg_time_ms, 2),
                    "min_time_ms": round(r.min_time_ms, 2),
                    "max_time_ms": round(r.max_time_ms, 2),
                    "p50_ms": round(r.p50_ms, 2),
                    "p95_ms": round(r.p95_ms, 2),
                    "p99_ms": round(r.p99_ms, 2),
                    "throughput_per_sec": round(r.throughput_per_sec, 2),
                    "memory_delta_mb": round(r.memory_delta_mb, 2),
                    "errors": r.errors,
                }
                for r in self.results
            ],
        }


class PerformanceBenchmark:
    """Comprehensive performance benchmarking framework."""

    def __init__(self, name: str = "nyra-benchmark") -> None:
        self._name = name
        self._suite = BenchmarkSuite(name=name)
        self._suite.environment = {
            "python_version": sys.version,
            "pid": os.getpid(),
        }

    async def run(
        self,
        name: str,
        func: Callable[[], Coroutine[Any, Any, Any]],
        iterations: int = 100,
        warmup: int = 10,
        timeout: float = 60.0,
    ) -> BenchmarkResult:
        """Run a benchmark function multiple times and collect stats."""
        logger.info("Running benchmark: %s (%d iterations)", name, iterations)

        # Warmup
        for _ in range(warmup):
            try:
                await asyncio.wait_for(func(), timeout=timeout)
            except Exception:
                pass

        gc.collect()
        mem_before = self._get_memory_mb()

        times: list[float] = []
        errors = 0
        start_total = time.monotonic()

        for _ in range(iterations):
            start = time.monotonic()
            try:
                await asyncio.wait_for(func(), timeout=timeout)
                elapsed = (time.monotonic() - start) * 1000
                times.append(elapsed)
            except Exception:
                errors += 1
                elapsed = (time.monotonic() - start) * 1000
                times.append(elapsed)

        total_time = (time.monotonic() - start_total) * 1000
        gc.collect()
        mem_after = self._get_memory_mb()

        if not times:
            times = [0.0]

        sorted_times = sorted(times)
        n = len(sorted_times)

        result = BenchmarkResult(
            name=name,
            iterations=iterations,
            total_time_ms=total_time,
            avg_time_ms=statistics.mean(times),
            min_time_ms=min(times),
            max_time_ms=max(times),
            p50_ms=sorted_times[int(n * 0.5)],
            p95_ms=sorted_times[int(n * 0.95)],
            p99_ms=sorted_times[min(int(n * 0.99), n - 1)],
            throughput_per_sec=iterations / (total_time / 1000) if total_time > 0 else 0,
            memory_before_mb=mem_before,
            memory_after_mb=mem_after,
            memory_delta_mb=mem_after - mem_before,
            errors=errors,
        )

        self._suite.add_result(result)
        logger.info(
            "Benchmark %s: avg=%.2fms, p95=%.2fms, p99=%.2fms, throughput=%.0f/s",
            name, result.avg_time_ms, result.p95_ms, result.p99_ms, result.throughput_per_sec,
        )
        return result

    def run_sync(
        self,
        name: str,
        func: Callable[[], Any],
        iterations: int = 100,
        warmup: int = 10,
    ) -> BenchmarkResult:
        """Run a synchronous benchmark function."""
        logger.info("Running sync benchmark: %s (%d iterations)", name, iterations)

        # Warmup
        for _ in range(warmup):
            try:
                func()
            except Exception:
                pass

        gc.collect()
        mem_before = self._get_memory_mb()

        times: list[float] = []
        errors = 0
        start_total = time.monotonic()

        for _ in range(iterations):
            start = time.monotonic()
            try:
                func()
                elapsed = (time.monotonic() - start) * 1000
                times.append(elapsed)
            except Exception:
                errors += 1
                elapsed = (time.monotonic() - start) * 1000
                times.append(elapsed)

        total_time = (time.monotonic() - start_total) * 1000
        gc.collect()
        mem_after = self._get_memory_mb()

        if not times:
            times = [0.0]

        sorted_times = sorted(times)
        n = len(sorted_times)

        result = BenchmarkResult(
            name=name,
            iterations=iterations,
            total_time_ms=total_time,
            avg_time_ms=statistics.mean(times),
            min_time_ms=min(times),
            max_time_ms=max(times),
            p50_ms=sorted_times[int(n * 0.5)],
            p95_ms=sorted_times[int(n * 0.95)],
            p99_ms=sorted_times[min(int(n * 0.99), n - 1)],
            throughput_per_sec=iterations / (total_time / 1000) if total_time > 0 else 0,
            memory_before_mb=mem_before,
            memory_after_mb=mem_after,
            memory_delta_mb=mem_after - mem_before,
            errors=errors,
        )

        self._suite.add_result(result)
        return result

    def get_suite(self) -> BenchmarkSuite:
        return self._suite

    def get_report(self) -> str:
        """Generate a human-readable benchmark report."""
        lines = [
            f"# Benchmark Report: {self._name}",
            f"",
            f"## Summary",
            f"",
        ]
        summary = self._suite.get_summary()
        for key, value in summary.items():
            if isinstance(value, float):
                lines.append(f"- **{key}**: {value:.2f}")
            else:
                lines.append(f"- **{key}**: {value}")

        lines.append(f"")
        lines.append(f"## Detailed Results")
        lines.append(f"")
        lines.append(f"| Benchmark | Avg (ms) | P95 (ms) | P99 (ms) | Throughput | Errors |")
        lines.append(f"|-----------|----------|----------|----------|------------|--------|")

        for r in self._suite.results:
            lines.append(
                f"| {r.name} | {r.avg_time_ms:.2f} | {r.p95_ms:.2f} | {r.p99_ms:.2f} | "
                f"{r.throughput_per_sec:.0f}/s | {r.errors} |"
            )

        return "\n".join(lines)

    @staticmethod
    def _get_memory_mb() -> float:
        """Get current process memory usage in MB."""
        try:
            import psutil
            process = psutil.Process(os.getpid())
            return process.memory_info().rss / (1024 * 1024)
        except ImportError:
            return 0.0
