"""
Skills Framework — Public API.

Provides the complete skills interface for the rest of Nyra.
"""

from skills.base import BaseSkill
from skills.context import SkillContext
from skills.executor import SkillExecutor
from skills.interfaces import (
    ExecutionMode,
    InputType,
    OutputType,
    PermissionLevel,
    RetryPolicy,
    RetryStrategy,
    SkillCategory,
    SkillMetadata,
    SkillOutput,
    SkillParameter,
    SkillStatus,
)
from skills.permissions import PermissionPolicy
from skills.registry import SkillRegistry
from skills.result import (
    SkillError,
    SkillPermissionError,
    SkillResult,
    SkillTimeoutError,
    SkillValidationError,
)
from skills.router import SkillRouter

__all__ = [
    # Core
    "BaseSkill",
    "SkillContext",
    "SkillResult",
    "SkillMetadata",
    # Engines
    "SkillRegistry",
    "SkillRouter",
    "SkillExecutor",
    "PermissionPolicy",
    # Enums
    "SkillCategory",
    "SkillStatus",
    "PermissionLevel",
    "ExecutionMode",
    "InputType",
    "OutputType",
    "RetryStrategy",
    # Config
    "SkillParameter",
    "SkillOutput",
    "RetryPolicy",
    # Errors
    "SkillError",
    "SkillTimeoutError",
    "SkillPermissionError",
    "SkillValidationError",
]
