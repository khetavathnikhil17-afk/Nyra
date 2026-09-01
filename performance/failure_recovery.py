"""
Failure Recovery — Graceful degradation under failure conditions.

Tests and implements recovery from database, Redis, network, and service failures.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Optional

logger = logging.getLogger("nyra.performance.failure_recovery")


@dataclass
class FailureScenario:
    """Definition of a failure scenario to test."""
    name: str
    description: str
    inject_fn: Callable[[], Coroutine[Any, Any, None]]
    recover_fn: Callable[[], Coroutine[Any, Any, None]]
    verify_fn: Callable[[], Coroutine[Any, Any, bool]]
    timeout_seconds: float = 30.0


@dataclass
class RecoveryResult:
    """Result of a failure recovery test."""
    scenario: str
    recovery_time_ms: float
    success: bool
    error: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class FailureRecoveryTester:
    """Tests system recovery from various failure conditions."""

    def __init__(self) -> None:
        self._scenarios: list[FailureScenario] = []
        self._results: list[RecoveryResult] = []

    def register_scenario(self, scenario: FailureScenario) -> None:
        """Register a failure scenario."""
        self._scenarios.append(scenario)

    async def test_scenario(self, scenario: FailureScenario) -> RecoveryResult:
        """Test a single failure scenario."""
        logger.info("Testing failure scenario: %s", scenario.name)

        # Inject failure
        start = time.monotonic()
        try:
            await asyncio.wait_for(
                scenario.inject_fn(),
                timeout=scenario.timeout_seconds,
            )
        except Exception as exc:
            return RecoveryResult(
                scenario=scenario.name,
                recovery_time_ms=0,
                success=False,
                error=f"Injection failed: {exc}",
            )

        # Wait briefly for failure to propagate
        await asyncio.sleep(0.5)

        # Attempt recovery
        try:
            await asyncio.wait_for(
                scenario.recover_fn(),
                timeout=scenario.timeout_seconds,
            )
        except Exception as exc:
            return RecoveryResult(
                scenario=scenario.name,
                recovery_time_ms=(time.monotonic() - start) * 1000,
                success=False,
                error=f"Recovery failed: {exc}",
            )

        # Verify recovery
        try:
            recovered = await asyncio.wait_for(
                scenario.verify_fn(),
                timeout=scenario.timeout_seconds,
            )
        except Exception as exc:
            return RecoveryResult(
                scenario=scenario.name,
                recovery_time_ms=(time.monotonic() - start) * 1000,
                success=False,
                error=f"Verification failed: {exc}",
            )

        elapsed = (time.monotonic() - start) * 1000
        result = RecoveryResult(
            scenario=scenario.name,
            recovery_time_ms=elapsed,
            success=recovered,
        )
        self._results.append(result)
        logger.info(
            "Scenario %s: recovered=%s, time=%.1fms",
            scenario.name, recovered, elapsed,
        )
        return result

    async def test_all(self) -> list[RecoveryResult]:
        """Test all registered scenarios."""
        results = []
        for scenario in self._scenarios:
            result = await self.test_scenario(scenario)
            results.append(result)
        return results

    def get_results(self) -> list[RecoveryResult]:
        return self._results

    def get_summary(self) -> dict[str, Any]:
        if not self._results:
            return {"total_scenarios": 0}
        passed = sum(1 for r in self._results if r.success)
        return {
            "total_scenarios": len(self._results),
            "passed": passed,
            "failed": len(self._results) - passed,
            "avg_recovery_time_ms": (
                sum(r.recovery_time_ms for r in self._results) / len(self._results)
            ),
        }
