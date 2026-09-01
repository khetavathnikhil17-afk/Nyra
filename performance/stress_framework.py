"""
Stress Testing Framework — Concurrent load testing for API, AI, and databases.

Tests system behavior under high load with configurable concurrency levels.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Optional

logger = logging.getLogger("nyra.performance.stress_test")


@dataclass
class StressTestResult:
    """Result of a stress test."""
    name: str
    concurrent_users: int
    total_requests: int
    successful: int
    failed: int
    total_time_ms: float
    avg_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    throughput_per_sec: float
    error_rate: float
    errors_by_type: dict[str, int] = field(default_factory=dict)
    memory_peak_mb: float = 0.0


class StressTest:
    """Stress testing framework for concurrent load testing."""

    def __init__(self, name: str = "nyra-stress") -> None:
        self._name = name
        self._results: list[StressTestResult] = []

    async def run(
        self,
        name: str,
        func: Callable[[int], Coroutine[Any, Any, Any]],
        concurrent_users: int,
        duration_seconds: float = 30.0,
        ramp_up_seconds: float = 5.0,
        timeout: float = 30.0,
    ) -> StressTestResult:
        """
        Run a stress test with concurrent users.

        Args:
            name: Test name
            func: Async function that takes user_id as parameter
            concurrent_users: Number of concurrent users
            duration_seconds: How long to run the test
            ramp_up_seconds: Time to ramp up all users
            timeout: Per-request timeout
        """
        logger.info(
            "Starting stress test: %s (users=%d, duration=%.1fs)",
            name, concurrent_users, duration_seconds,
        )

        latencies: list[float] = []
        errors_by_type: dict[str, int] = {}
        successful = 0
        failed = 0
        start_time = time.monotonic()
        end_time = start_time + duration_seconds

        # Create semaphore to limit concurrency
        semaphore = asyncio.Semaphore(concurrent_users)

        async def user_task(user_id: int) -> None:
            nonlocal successful, failed
            # Stagger start based on ramp-up
            delay = (ramp_up_seconds * user_id) / concurrent_users
            await asyncio.sleep(delay)

            while time.monotonic() < end_time:
                async with semaphore:
                    request_start = time.monotonic()
                    try:
                        await asyncio.wait_for(func(user_id), timeout=timeout)
                        elapsed = (time.monotonic() - request_start) * 1000
                        latencies.append(elapsed)
                        successful += 1
                    except asyncio.TimeoutError:
                        elapsed = (time.monotonic() - request_start) * 1000
                        latencies.append(elapsed)
                        errors_by_type["timeout"] = errors_by_type.get("timeout", 0) + 1
                        failed += 1
                    except Exception as exc:
                        elapsed = (time.monotonic() - request_start) * 1000
                        latencies.append(elapsed)
                        error_type = type(exc).__name__
                        errors_by_type[error_type] = errors_by_type.get(error_type, 0) + 1
                        failed += 1

                # Small delay between requests per user
                await asyncio.sleep(0.01)

        # Launch all user tasks
        tasks = [asyncio.create_task(user_task(i)) for i in range(concurrent_users)]
        await asyncio.gather(*tasks, return_exceptions=True)

        total_time = (time.monotonic() - start_time) * 1000
        total_requests = successful + failed

        if not latencies:
            latencies = [0.0]

        sorted_latencies = sorted(latencies)
        n = len(sorted_latencies)

        # Get memory peak
        try:
            import psutil
            process = psutil.Process(os.getpid())
            memory_peak = process.memory_info().rss / (1024 * 1024)
        except ImportError:
            memory_peak = 0.0

        result = StressTestResult(
            name=name,
            concurrent_users=concurrent_users,
            total_requests=total_requests,
            successful=successful,
            failed=failed,
            total_time_ms=total_time,
            avg_latency_ms=sum(latencies) / len(latencies),
            min_latency_ms=min(latencies),
            max_latency_ms=max(latencies),
            p50_ms=sorted_latencies[int(n * 0.5)],
            p95_ms=sorted_latencies[int(n * 0.95)],
            p99_ms=sorted_latencies[min(int(n * 0.99), n - 1)],
            throughput_per_sec=total_requests / (total_time / 1000) if total_time > 0 else 0,
            error_rate=failed / total_requests if total_requests > 0 else 0.0,
            errors_by_type=errors_by_type,
            memory_peak_mb=memory_peak,
        )

        self._results.append(result)
        logger.info(
            "Stress test %s: users=%d, requests=%d, success=%d, failed=%d, "
            "avg_latency=%.2fms, throughput=%.0f/s, error_rate=%.2f%%",
            name, concurrent_users, total_requests, successful, failed,
            result.avg_latency_ms, result.throughput_per_sec, result.error_rate * 100,
        )
        return result

    def get_results(self) -> list[StressTestResult]:
        return self._results

    def get_summary(self) -> dict[str, Any]:
        if not self._results:
            return {"total_tests": 0}
        return {
            "total_tests": len(self._results),
            "total_requests": sum(r.total_requests for r in self._results),
            "total_successful": sum(r.successful for r in self._results),
            "total_failed": sum(r.failed for r in self._results),
            "avg_error_rate": sum(r.error_rate for r in self._results) / len(self._results),
            "peak_throughput": max(r.throughput_per_sec for r in self._results),
            "peak_concurrent": max(r.concurrent_users for r in self._results),
        }

    def get_report(self) -> str:
        """Generate a human-readable stress test report."""
        lines = [
            f"# Stress Test Report: {self._name}",
            f"",
            f"## Summary",
            f"",
        ]
        summary = self.get_summary()
        for key, value in summary.items():
            if isinstance(value, float):
                lines.append(f"- **{key}**: {value:.2f}")
            else:
                lines.append(f"- **{key}**: {value}")

        lines.append(f"")
        lines.append(f"## Detailed Results")
        lines.append(f"")
        lines.append(
            f"| Users | Requests | Success | Failed | Avg Latency | P95 | Throughput | Error Rate |"
        )
        lines.append(
            f"|-------|----------|---------|--------|-------------|-----|------------|------------|"
        )

        for r in self._results:
            lines.append(
                f"| {r.concurrent_users} | {r.total_requests} | {r.successful} | {r.failed} | "
                f"{r.avg_latency_ms:.2f}ms | {r.p95_ms:.2f}ms | {r.throughput_per_sec:.0f}/s | "
                f"{r.error_rate * 100:.2f}% |"
            )

        return "\n".join(lines)
