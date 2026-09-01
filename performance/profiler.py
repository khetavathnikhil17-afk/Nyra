"""
Performance Profiler — Operation timing, memory tracking, function tracing.

Lightweight profiling with context managers for production use.
"""

from __future__ import annotations

import functools
import gc
import logging
import threading
import time
from collections import defaultdict
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import ProfileMode, ProfileResult

logger = logging.getLogger("nyra.performance.profiler")


class PerformanceProfiler:
    """In-process performance profiler with percentile tracking."""

    def __init__(self, mode: ProfileMode = ProfileMode.LIGHTWEIGHT) -> None:
        self._mode = mode
        self._lock = threading.Lock()
        self._results: dict[str, ProfileResult] = {}
        self._active_timers: dict[str, float] = {}
        self._function_traces: dict[str, list[float]] = defaultdict(list)

    def start(self, operation: str) -> None:
        self._active_timers[operation] = time.monotonic()

    def stop(self, operation: str) -> float:
        start = self._active_timers.pop(operation, None)
        if start is None:
            return 0.0
        duration_ms = (time.monotonic() - start) * 1000
        self.record(operation, duration_ms)
        return duration_ms

    def record(self, operation: str, duration_ms: float) -> None:
        with self._lock:
            if operation not in self._results:
                self._results[operation] = ProfileResult(
                    operation=operation,
                    mode=self._mode,
                )
            result = self._results[operation]
            result.total_calls += 1
            result.total_time_ms += duration_ms
            result.avg_time_ms = result.total_time_ms / result.total_calls
            result.min_time_ms = min(result.min_time_ms, duration_ms)
            result.max_time_ms = max(result.max_time_ms, duration_ms)
            result.call_times.append(duration_ms)
            if len(result.call_times) > 10000:
                while len(result.call_times) > 5000:
                    result.call_times.popleft()
            self._update_percentiles(result)

    def _update_percentiles(self, result: ProfileResult) -> None:
        if not result.call_times:
            return
        sorted_times = sorted(result.call_times)
        n = len(sorted_times)
        result.p50_ms = sorted_times[int(n * 0.5)] if n > 0 else 0.0
        result.p90_ms = sorted_times[int(n * 0.9)] if n > 1 else sorted_times[-1]
        result.p95_ms = sorted_times[int(n * 0.95)] if n > 1 else sorted_times[-1]
        result.p99_ms = sorted_times[min(int(n * 0.99), n - 1)] if n > 0 else 0.0

    def get_result(self, operation: str) -> ProfileResult | None:
        with self._lock:
            return self._results.get(operation)

    def get_all_results(self) -> list[ProfileResult]:
        with self._lock:
            return list(self._results.values())

    def get_top_slow(self, limit: int = 10) -> list[ProfileResult]:
        with self._lock:
            return sorted(
                self._results.values(),
                key=lambda r: r.avg_time_ms,
                reverse=True,
            )[:limit]

    def get_summary(self) -> dict[str, Any]:
        with self._lock:
            results = list(self._results.values())
        if not results:
            return {"total_operations": 0}
        total_calls = sum(r.total_calls for r in results)
        total_time = sum(r.total_time_ms for r in results)
        return {
            "total_operations": len(results),
            "total_calls": total_calls,
            "total_time_ms": total_time,
            "avg_time_ms": total_time / total_calls if total_calls > 0 else 0.0,
            "slowest_operation": max(results, key=lambda r: r.avg_time_ms).operation,
            "fastest_operation": min(results, key=lambda r: r.avg_time_ms).operation,
        }

    def reset(self) -> None:
        with self._lock:
            self._results.clear()
            self._active_timers.clear()

    def get_memory_snapshot(self) -> dict[str, Any]:
        gc.collect()
        import sys
        return {
            "gc_gen0": gc.get_count()[0],
            "gc_gen1": gc.get_count()[1],
            "gc_gen2": gc.get_count()[2],
            "objects_tracked": len(gc.get_objects()),
        }


def profile_operation(
    profiler: PerformanceProfiler,
    operation: str,
) -> Callable:
    """Decorator to profile a function."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            profiler.start(operation)
            try:
                return await func(*args, **kwargs)
            finally:
                profiler.stop(operation)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            profiler.start(operation)
            try:
                return func(*args, **kwargs)
            finally:
                profiler.stop(operation)

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


class ProfilerContextManager:
    """Context manager for profiling blocks."""

    def __init__(self, profiler: PerformanceProfiler, operation: str) -> None:
        self._profiler = profiler
        self._operation = operation
        self._duration_ms = 0.0

    async def __aenter__(self):
        self._profiler.start(self._operation)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self._duration_ms = self._profiler.stop(self._operation)
        return False

    def __enter__(self):
        self._profiler.start(self._operation)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._duration_ms = self._profiler.stop(self._operation)
        return False

    @property
    def duration_ms(self) -> float:
        return self._duration_ms
