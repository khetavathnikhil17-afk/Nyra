"""
Skills Framework — Interfaces and Data Types.

Defines all data structures, enums, and protocols for the
skills subsystem. These types are the contract between
skills and the rest of Nyra's architecture.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Protocol, runtime_checkable


# ============================================================
# Enums
# ============================================================


class SkillCategory(Enum):
    """Skill categories for organization and discovery."""
    INFORMATION = "information"
    COMMUNICATION = "communication"
    PRODUCTIVITY = "productivity"
    MEDIA = "media"
    DEVELOPMENT = "development"
    SYSTEM = "system"
    CREATIVE = "creative"
    ANALYSIS = "analysis"
    UTILITY = "utility"


class PermissionLevel(Enum):
    """Permission levels for skill access control."""
    PUBLIC = "public"              # Anyone can use
    AUTHENTICATED = "authenticated"  # Must be logged in
    OWNER_ONLY = "owner_only"     # Only the owner
    DANGEROUS = "dangerous"       # Requires explicit consent
    ADMINISTRATOR = "administrator"  # Admin only


class SkillStatus(Enum):
    """Current status of a skill."""
    ACTIVE = "active"
    DISABLED = "disabled"
    ERROR = "error"
    LOADING = "loading"


class ExecutionMode(Enum):
    """How a skill should be executed."""
    SEQUENTIAL = "sequential"     # Run one at a time
    PARALLEL = "parallel"         # Can run alongside others
    EXCLUSIVE = "exclusive"       # Must run alone


class InputType(Enum):
    """Supported input types for skill parameters."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    JSON = "json"
    FILE = "file"
    ANY = "any"


class OutputType(Enum):
    """Supported output types from skills."""
    TEXT = "text"
    JSON = "json"
    FILE = "file"
    STREAM = "stream"
    ANY = "any"


class RetryStrategy(Enum):
    """How to retry failed skill executions."""
    NONE = "none"
    FIXED = "fixed"               # Fixed delay between retries
    EXPONENTIAL = "exponential"   # Exponential backoff
    LINEAR = "linear"             # Linear backoff


# ============================================================
# Core data classes
# ============================================================


@dataclass
class SkillParameter:
    """Describes a single parameter a skill accepts."""
    name: str
    type: InputType = InputType.STRING
    description: str = ""
    required: bool = True
    default: Any = None
    constraints: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type.value,
            "description": self.description,
            "required": self.required,
            "default": self.default,
            "constraints": self.constraints,
        }


@dataclass
class SkillOutput:
    """Describes a single output a skill produces."""
    name: str
    type: OutputType = OutputType.TEXT
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type.value,
            "description": self.description,
        }


@dataclass
class RetryPolicy:
    """Configuration for skill retry behavior."""
    strategy: RetryStrategy = RetryStrategy.NONE
    max_retries: int = 3
    base_delay_ms: float = 1000.0
    max_delay_ms: float = 30000.0
    backoff_multiplier: float = 2.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy.value,
            "max_retries": self.max_retries,
            "base_delay_ms": self.base_delay_ms,
            "max_delay_ms": self.max_delay_ms,
            "backoff_multiplier": self.backoff_multiplier,
        }


@dataclass
class SkillMetadata:
    """
    Complete metadata for a skill.

    This is what the registry stores and the router uses
    for skill discovery and ranking.
    """
    id: str
    name: str
    description: str
    category: SkillCategory
    version: str = "1.0.0"
    required_permissions: List[PermissionLevel] = field(default_factory=list)
    supported_inputs: List[SkillParameter] = field(default_factory=list)
    supported_outputs: List[SkillOutput] = field(default_factory=list)
    timeout_ms: float = 30000.0
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    execution_mode: ExecutionMode = ExecutionMode.SEQUENTIAL
    tags: List[str] = field(default_factory=list)
    author: str = "Nyra"
    enabled: bool = True
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "version": self.version,
            "required_permissions": [p.value for p in self.required_permissions],
            "supported_inputs": [p.to_dict() for p in self.supported_inputs],
            "supported_outputs": [o.to_dict() for o in self.supported_outputs],
            "timeout_ms": self.timeout_ms,
            "retry_policy": self.retry_policy.to_dict(),
            "execution_mode": self.execution_mode.value,
            "tags": self.tags,
            "author": self.author,
            "enabled": self.enabled,
            "dependencies": self.dependencies,
        }


@dataclass
class SkillTrace:
    """Execution trace for debugging and analytics."""
    skill_id: str
    started_at: float = 0.0
    completed_at: float = 0.0
    duration_ms: float = 0.0
    success: bool = True
    error: Optional[str] = None
    retry_count: int = 0
    input_params: Dict[str, Any] = field(default_factory=dict)
    output_summary: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error": self.error,
            "retry_count": self.retry_count,
            "input_params": self.input_params,
            "output_summary": self.output_summary,
        }


# ============================================================
# Protocols
# ============================================================


@runtime_checkable
class SkillProtocol(Protocol):
    """Protocol defining what a skill must implement."""

    @property
    def metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        ...

    async def execute(
        self,
        params: Dict[str, Any],
        context: Any,
    ) -> Any:
        """Execute the skill with given parameters."""
        ...

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        """Validate input parameters."""
        ...

    async def health_check(self) -> bool:
        """Check if the skill is healthy and ready."""
        ...


@runtime_checkable
class SkillStoreProtocol(Protocol):
    """Protocol for skill persistence (optional)."""

    async def save_skill_state(
        self,
        skill_id: str,
        state: Dict[str, Any],
    ) -> None:
        ...

    async def load_skill_state(
        self,
        skill_id: str,
    ) -> Optional[Dict[str, Any]]:
        ...
