"""
Graceful Shutdown — Save pending data, flush logs/metrics, close resources.

Ensures clean shutdown of all subsystems.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Coroutine

logger = logging.getLogger("nyra.observability.graceful_shutdown")


class GracefulShutdownManager:
    """Manages orderly shutdown of all subsystems."""

    def __init__(self) -> None:
        self._shutdown_hooks: list[tuple[str, Callable[[], Coroutine[Any, Any, None]], float]] = []
        self._shutdown_timeout = 30.0
        self._is_shutting_down = False

    def register(
        self,
        name: str,
        hook: Callable[[], Coroutine[Any, Any, None]],
        priority: float = 100.0,
    ) -> None:
        """Register a shutdown hook with priority (lower = earlier)."""
        self._shutdown_hooks.append((name, hook, priority))
        self._shutdown_hooks.sort(key=lambda x: x[2])

    async def shutdown(self, timeout: float | None = None) -> dict[str, Any]:
        """
        Execute all shutdown hooks in priority order.

        Returns a summary of what was shut down.
        """
        if self._is_shutting_down:
            logger.warning("Shutdown already in progress")
            return {"status": "already_shutting_down"}

        self._is_shutting_down = True
        effective_timeout = timeout or self._shutdown_timeout
        start = time.monotonic()
        results: dict[str, Any] = {}

        logger.info(
            "Starting graceful shutdown (%d hooks, timeout=%.1fs)",
            len(self._shutdown_hooks),
            effective_timeout,
        )

        for name, hook, _priority in self._shutdown_hooks:
            elapsed = time.monotonic() - start
            remaining = effective_timeout - elapsed
            if remaining <= 0:
                logger.warning("Shutdown timeout reached, skipping remaining hooks")
                results["timeout_reached"] = True
                break

            try:
                logger.info("Shutting down: %s", name)
                await asyncio.wait_for(hook(), timeout=remaining)
                results[name] = "ok"
                logger.info("Shutdown complete: %s", name)
            except asyncio.TimeoutError:
                results[name] = "timeout"
                logger.warning("Shutdown timeout: %s", name)
            except Exception as exc:
                results[name] = f"error: {exc}"
                logger.error("Shutdown error for %s: %s", name, exc)

        elapsed_total = time.monotonic() - start
        results["total_time_seconds"] = round(elapsed_total, 3)
        results["status"] = "completed"

        logger.info("Graceful shutdown completed in %.3fs", elapsed_total)
        return results

    @property
    def is_shutting_down(self) -> bool:
        return self._is_shutting_down
