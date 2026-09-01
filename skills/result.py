"""
Skills Framework — Result Types.

Structured result types for skill execution, supporting
success, failure, and partial results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from skills.interfaces import SkillTrace


@dataclass
class SkillResult:
    """
    Result of a skill execution.

    Supports success, failure, and partial results.
    Always includes execution trace for debugging.
    """
    success: bool
    data: Any = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    trace: Optional[SkillTrace] = None
    citations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def ok(
        cls,
        data: Any,
        *,
        citations: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "SkillResult":
        """Create a successful result."""
        return cls(
            success=True,
            data=data,
            citations=citations or [],
            metadata=metadata or {},
        )

    @classmethod
    def fail(
        cls,
        error: str,
        *,
        error_code: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "SkillResult":
        """Create a failure result."""
        return cls(
            success=False,
            error=error,
            error_code=error_code,
            metadata=metadata or {},
        )

    @classmethod
    def partial(
        cls,
        data: Any,
        error: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "SkillResult":
        """Create a partial result (some data, but with errors)."""
        return cls(
            success=True,
            data=data,
            error=error,
            metadata=metadata or {},
        )

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "success": self.success,
            "data": self.data,
            "citations": self.citations,
        }
        if self.error:
            result["error"] = self.error
        if self.error_code:
            result["error_code"] = self.error_code
        if self.trace:
            result["trace"] = self.trace.to_dict()
        if self.metadata:
            result["metadata"] = self.metadata
        return result

    def to_text(self) -> str:
        """Convert result to human-readable text."""
        if not self.success:
            return f"Error: {self.error}"
        if isinstance(self.data, str):
            return self.data
        if isinstance(self.data, dict):
            parts = []
            for k, v in self.data.items():
                parts.append(f"{k}: {v}")
            return ", ".join(parts)
        return str(self.data)


class SkillError(Exception):
    """Base exception for skill execution errors."""

    def __init__(
        self,
        message: str,
        skill_id: Optional[str] = None,
        error_code: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        super().__init__(message)
        self.skill_id = skill_id
        self.error_code = error_code
        self.cause = cause


class SkillTimeoutError(SkillError):
    """Raised when a skill execution times out."""
    pass


class SkillPermissionError(SkillError):
    """Raised when a skill lacks required permissions."""
    pass


class SkillNotFoundError(SkillError):
    """Raised when a requested skill doesn't exist."""
    pass


class SkillValidationError(SkillError):
    """Raised when skill input validation fails."""
    pass


class SkillDependencyError(SkillError):
    """Raised when a skill dependency is not met."""
    pass
