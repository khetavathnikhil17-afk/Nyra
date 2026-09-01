"""
Skills Framework — Base Skill Class.

Abstract base class that all skills must extend.
Provides common functionality and enforces the skill interface.
"""

from __future__ import annotations

import abc
import time
from typing import Any, Dict, List, Optional

from skills.context import SkillContext
from skills.interfaces import (
    ExecutionMode,
    PermissionLevel,
    RetryPolicy,
    RetryStrategy,
    SkillCategory,
    SkillMetadata,
    SkillParameter,
    SkillOutput,
    SkillStatus,
)
from skills.result import SkillResult


class BaseSkill(abc.ABC):
    """
    Abstract base class for all Nyra skills.

    Subclasses must implement:
        - _execute(params, context) -> Any
        - metadata (property)

    Optionally override:
        - validate_params(params) -> bool
        - health_check() -> bool
        - on_error(error, params, context) -> Optional[SkillResult]
    """

    def __init__(self) -> None:
        self._status = SkillStatus.ACTIVE
        self._execution_count = 0
        self._error_count = 0
        self._total_duration_ms = 0.0

    @property
    def metadata(self) -> SkillMetadata:
        """Get skill metadata. Subclasses must implement."""
        raise NotImplementedError

    @property
    def status(self) -> SkillStatus:
        """Get current skill status."""
        return self._status

    @property
    def is_active(self) -> bool:
        """Check if the skill is active and ready."""
        return self._status == SkillStatus.ACTIVE

    @property
    def stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        avg_duration = (
            self._total_duration_ms / self._execution_count
            if self._execution_count > 0
            else 0.0
        )
        return {
            "execution_count": self._execution_count,
            "error_count": self._error_count,
            "success_rate": (
                (self._execution_count - self._error_count)
                / max(1, self._execution_count)
            ),
            "avg_duration_ms": avg_duration,
            "total_duration_ms": self._total_duration_ms,
        }

    async def execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> SkillResult:
        """
        Execute the skill with given parameters.

        This is the main entry point. It handles:
        1. Status check
        2. Parameter validation
        3. Actual execution
        4. Statistics tracking
        """
        if self._status != SkillStatus.ACTIVE:
            return SkillResult.fail(
                f"Skill {self.metadata.id} is not active (status: {self._status.value})",
                error_code="SKILL_INACTIVE",
            )

        # Validate parameters
        if not await self.validate_params(params):
            return SkillResult.fail(
                f"Invalid parameters for skill {self.metadata.id}",
                error_code="VALIDATION_ERROR",
            )

        start = time.perf_counter()
        try:
            result_data = await self._execute(params, context)
            elapsed = (time.perf_counter() - start) * 1000

            self._execution_count += 1
            self._total_duration_ms += elapsed

            # Wrap raw result in SkillResult
            if isinstance(result_data, SkillResult):
                result = result_data
            else:
                result = SkillResult.ok(result_data)

            return result

        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000
            self._execution_count += 1
            self._error_count += 1
            self._total_duration_ms += elapsed

            # Let subclasses handle specific errors
            handled = await self.on_error(e, params, context)
            if handled is not None:
                return handled

            return SkillResult.fail(
                f"Skill {self.metadata.id} failed: {e}",
                error_code="EXECUTION_ERROR",
            )

    @abc.abstractmethod
    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        """
        Actual skill implementation.

        Subclasses implement their logic here.
        Returns raw result (will be wrapped in SkillResult).
        """
        ...

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        """
        Validate input parameters.

        Default implementation checks required parameters exist.
        Override for custom validation.
        """
        for param in self.metadata.supported_inputs:
            if param.required and param.name not in params:
                if param.default is None:
                    return False
        return True

    async def health_check(self) -> bool:
        """
        Check if the skill is healthy.

        Override to implement custom health checks
        (e.g., API connectivity, credential validity).
        """
        return self._status == SkillStatus.ACTIVE

    async def on_error(
        self,
        error: Exception,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Optional[SkillResult]:
        """
        Handle execution errors.

        Return a SkillResult to override default error handling.
        Return None to use default error handling.
        """
        return None

    def enable(self) -> None:
        """Enable the skill."""
        self._status = SkillStatus.ACTIVE

    def disable(self) -> None:
        """Disable the skill."""
        self._status = SkillStatus.DISABLED

    def to_dict(self) -> Dict[str, Any]:
        """Serialize skill to dict."""
        return {
            "metadata": self.metadata.to_dict(),
            "status": self._status.value,
            "stats": self.stats,
        }
