"""
Startup Banner — System info display on startup.

Prints version, environment, database status, and loaded modules.
"""

from __future__ import annotations

import logging
import time

from observability.system_metrics import SystemMetricsCollector

logger = logging.getLogger("nyra.startup.banner")


def print_startup_banner(
    *,
    version: str = "0.1.0",
    environment: str = "development",
    db_ok: bool = True,
    redis_ok: bool = False,
    modules: list[str] | None = None,
) -> str:
    """
    Print a startup banner with system info.

    Returns the banner string for logging.
    """
    sys_metrics = SystemMetricsCollector()
    os_info = sys_metrics.get_os_info()
    mem = sys_metrics.get_memory_usage()

    banner_lines = [
        "",
        "=" * 60,
        f"  Nyra v{version} ({environment})",
        "=" * 60,
        f"  Python     : {os_info['python_version']}",
        f"  OS         : {os_info['system']} {os_info['release']}",
        f"  Machine    : {os_info['machine']}",
        f"  PID        : {sys_metrics._pid}",
        f"  Memory RSS : {mem.get('rss_mb', 0):.1f} MB",
        f"  Database   : {'OK' if db_ok else 'FAILED'}",
        f"  Redis      : {'OK' if redis_ok else 'unavailable'}",
        f"  Modules    : {', '.join(modules) if modules else 'none'}",
        f"  Started at : {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
        "=" * 60,
        "",
    ]

    banner = "\n".join(banner_lines)
    logger.info(banner)
    return banner


def print_shutdown_banner(version: str = "0.1.0") -> str:
    """Print a shutdown banner."""
    banner = (
        f"\n{'=' * 60}\n"
        f"  Nyra v{version} shutting down\n"
        f"  {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}\n"
        f"{'=' * 60}\n"
    )
    logger.info(banner)
    return banner
