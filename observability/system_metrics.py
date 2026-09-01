"""
System Metrics — CPU, memory, threads, uptime, and process metrics.

Collects system-level metrics for observability and diagnostics.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

logger = logging.getLogger("nyra.observability.system_metrics")


class SystemMetricsCollector:
    """Collects system-level metrics: CPU, memory, threads, uptime."""

    def __init__(self) -> None:
        self._start_time = time.time()
        self._pid = os.getpid()
        self._thread_count_at_start = threading.active_count()

    def get_process_uptime(self) -> float:
        """Get process uptime in seconds."""
        return time.time() - self._start_time

    def get_memory_usage(self) -> dict[str, Any]:
        """Get memory usage statistics."""
        try:
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF)
            return {
                "rss_mb": round(usage.ru_maxrss / 1024, 2),
                "user_time_s": round(usage.ru_utime, 2),
                "system_time_s": round(usage.ru_stime, 2),
            }
        except (ImportError, AttributeError):
            pass

        try:
            import psutil
            process = psutil.Process(self._pid)
            mem_info = process.memory_info()
            return {
                "rss_mb": round(mem_info.rss / (1024 * 1024), 2),
                "vms_mb": round(mem_info.vms / (1024 * 1024), 2),
                "percent": process.memory_percent(),
            }
        except ImportError:
            pass

        return {"rss_mb": 0, "vms_mb": 0, "percent": 0.0}

    def get_thread_count(self) -> int:
        """Get current thread count."""
        return threading.active_count()

    def get_cpu_usage(self) -> dict[str, Any]:
        """Get CPU usage statistics."""
        try:
            import psutil
            cpu_percent = psutil.cpu_percent(interval=0.1)
            cpu_count = psutil.cpu_count()
            load_avg = os.getloadavg() if hasattr(os, "getloadavg") else (0, 0, 0)
            return {
                "percent": cpu_percent,
                "count": cpu_count,
                "load_avg_1m": round(load_avg[0], 2),
                "load_avg_5m": round(load_avg[1], 2),
                "load_avg_15m": round(load_avg[2], 2),
            }
        except (ImportError, OSError):
            pass

        try:
            load_avg = os.getloadavg() if hasattr(os, "getloadavg") else (0, 0, 0)
            return {
                "percent": 0.0,
                "count": os.cpu_count() or 0,
                "load_avg_1m": round(load_avg[0], 2),
                "load_avg_5m": round(load_avg[1], 2),
                "load_avg_15m": round(load_avg[2], 2),
            }
        except (AttributeError, OSError):
            pass

        return {"percent": 0.0, "count": 0, "load_avg_1m": 0.0, "load_avg_5m": 0.0, "load_avg_15m": 0.0}

    def get_all_metrics(self) -> dict[str, Any]:
        """Get all system metrics."""
        return {
            "uptime_seconds": round(self.get_process_uptime(), 2),
            "pid": self._pid,
            "thread_count": self.get_thread_count(),
            "memory": self.get_memory_usage(),
            "cpu": self.get_cpu_usage(),
        }

    def get_python_version(self) -> str:
        """Get Python version string."""
        import sys
        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    def get_os_info(self) -> dict[str, str]:
        """Get OS information."""
        import platform
        return {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python_version": self.get_python_version(),
        }
