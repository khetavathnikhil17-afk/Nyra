"""
Agent Framework — Interfaces and Data Structures.

All modules communicate through these dataclasses, enums, and protocols.
No concrete implementations live here — only contracts.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Protocol, runtime_checkable


# ─── Enums ────────────────────────────────────────────────────────────────────

class GoalState(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GoalPriority(int, Enum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2
    CRITICAL = 3


class TaskState(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    WAITING_APPROVAL = "waiting_approval"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class TaskType(str, Enum):
    SKILL_CALL = "skill_call"
    BRAIN_PROCESS = "brain_process"
    CONDITIONAL = "conditional"
    PARALLEL_GROUP = "parallel_group"
    WAIT = "wait"
    APPROVAL = "approval"


class WorkflowState(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    WAITING_APPROVAL = "waiting_approval"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


class ApprovalRiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RecoveryStrategy(str, Enum):
    RETRY = "retry"
    SKIP = "skip"
    FALLBACK = "fallback"
    ROLLBACK = "rollback"
    PAUSE_AND_NOTIFY = "pause_and_notify"
    ABORT = "abort"


class ConditionOperator(str, Enum):
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    GREATER_THAN = "greater_than"
    LESS_THAN = "less_than"
    CONTAINS = "contains"
    AND = "and"
    OR = "or"


# ─── Dataclasses — Goal ──────────────────────────────────────────────────────

@dataclass
class Goal:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    title: str = ""
    description: str = ""
    state: GoalState = GoalState.DRAFT
    priority: GoalPriority = GoalPriority.MEDIUM
    parent_goal_id: Optional[str] = None
    child_goal_ids: List[str] = field(default_factory=list)
    task_ids: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    deadline: Optional[datetime] = None
    result: Optional[str] = None
    error: Optional[str] = None

    @property
    def is_terminal(self) -> bool:
        return self.state in (GoalState.COMPLETED, GoalState.FAILED, GoalState.CANCELLED)


# ─── Dataclasses — Task ──────────────────────────────────────────────────────

@dataclass
class Task:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    goal_id: str = ""
    title: str = ""
    description: str = ""
    task_type: TaskType = TaskType.SKILL_CALL
    state: TaskState = TaskState.PENDING
    priority: GoalPriority = GoalPriority.MEDIUM
    dependencies: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    skill_name: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout_ms: float = 30000.0
    result: Optional[Any] = None
    error: Optional[str] = None
    approval_required: bool = False
    approval_id: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    execution_time_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_terminal(self) -> bool:
        return self.state in (
            TaskState.COMPLETED, TaskState.FAILED,
            TaskState.SKIPPED, TaskState.CANCELLED,
        )


# ─── Dataclasses — Workflow ──────────────────────────────────────────────────

@dataclass
class Condition:
    field_name: str = ""
    operator: ConditionOperator = ConditionOperator.EQUALS
    value: Any = None
    conditions: List["Condition"] = field(default_factory=list)

    def evaluate(self, context: Dict[str, Any]) -> bool:
        if self.operator == ConditionOperator.AND:
            return all(c.evaluate(context) for c in self.conditions)
        if self.operator == ConditionOperator.OR:
            return any(c.evaluate(context) for c in self.conditions)
        actual = context.get(self.field_name)
        if self.operator == ConditionOperator.EQUALS:
            return actual == self.value
        if self.operator == ConditionOperator.NOT_EQUALS:
            return actual != self.value
        if self.operator == ConditionOperator.GREATER_THAN:
            return actual is not None and actual > self.value
        if self.operator == ConditionOperator.LESS_THAN:
            return actual is not None and actual < self.value
        if self.operator == ConditionOperator.CONTAINS:
            return actual is not None and self.value in actual
        return False


@dataclass
class WorkflowStep:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str = ""
    order: int = 0
    condition: Optional[Condition] = None
    on_success: Optional[str] = None
    on_failure: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Workflow:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    goal_id: str = ""
    user_id: str = ""
    title: str = ""
    description: str = ""
    state: WorkflowState = WorkflowState.IDLE
    steps: List[WorkflowStep] = field(default_factory=list)
    task_ids: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    current_step_index: int = 0
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_terminal(self) -> bool:
        return self.state in (
            WorkflowState.COMPLETED, WorkflowState.FAILED, WorkflowState.CANCELLED,
        )

    @property
    def current_step(self) -> Optional[WorkflowStep]:
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None


# ─── Dataclasses — Approval ──────────────────────────────────────────────────

@dataclass
class ApprovalRequest:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    task_id: str = ""
    workflow_id: str = ""
    action_description: str = ""
    risk_level: ApprovalRiskLevel = ApprovalRiskLevel.MEDIUM
    status: ApprovalStatus = ApprovalStatus.PENDING
    requires_explicit: bool = True
    timeout_seconds: float = 300.0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    responded_at: Optional[datetime] = None
    response_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_expired(self) -> bool:
        if self.status != ApprovalStatus.PENDING:
            return False
        elapsed = (datetime.now(timezone.utc) - self.created_at).total_seconds()
        return elapsed > self.timeout_seconds


# ─── Dataclasses — Progress ──────────────────────────────────────────────────

@dataclass
class ProgressUpdate:
    workflow_id: str = ""
    current_step: int = 0
    total_steps: int = 0
    completed_steps: int = 0
    failed_steps: int = 0
    skipped_steps: int = 0
    execution_time_ms: float = 0.0
    estimated_remaining_ms: float = 0.0
    success_rate: float = 0.0
    current_task_title: str = ""
    state: WorkflowState = WorkflowState.IDLE
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ─── Dataclasses — Recovery ──────────────────────────────────────────────────

@dataclass
class RecoveryAction:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str = ""
    strategy: RecoveryStrategy = RecoveryStrategy.RETRY
    description: str = ""
    attempt: int = 0
    max_attempts: int = 3
    delay_ms: float = 1000.0
    backoff_multiplier: float = 2.0
    fallback_value: Any = None
    executed: bool = False
    result: Optional[Any] = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ─── Dataclasses — Scheduler ─────────────────────────────────────────────────

@dataclass
class ScheduledEntry:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    workflow_id: str = ""
    task_id: Optional[str] = None
    action: str = ""
    delay_seconds: float = 0.0
    recurring: bool = False
    interval_seconds: float = 0.0
    max_occurrences: int = 1
    occurrence_count: int = 0
    scheduled_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    execute_at: Optional[datetime] = None
    cancelled: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def should_execute(self) -> bool:
        if self.cancelled:
            return False
        if self.occurrence_count >= self.max_occurrences:
            return False
        if self.execute_at and datetime.now(timezone.utc) >= self.execute_at:
            return True
        return False


# ─── Dataclasses — Workflow Context ──────────────────────────────────────────

@dataclass
class WorkflowContext:
    user_id: str = ""
    workflow_id: str = ""
    goal_id: str = ""
    variables: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    approvals_pending: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_variable(self, key: str, default: Any = None) -> Any:
        return self.variables.get(key, default)

    def set_variable(self, key: str, value: Any) -> None:
        self.variables[key] = value

    def set_output(self, key: str, value: Any) -> None:
        self.outputs[key] = value


# ─── Protocols ────────────────────────────────────────────────────────────────

@runtime_checkable
class BrainIntegration(Protocol):
    """Protocol for Brain Orchestrator integration."""

    async def process(
        self,
        user_message: str,
        user_id: str,
        conversation_history: Optional[List[Any]] = None,
        context_overrides: Optional[Dict[str, Any]] = None,
    ) -> Any: ...


@runtime_checkable
class TaskExecutor(Protocol):
    """Protocol for task execution backends."""

    async def execute_task(
        self,
        task: Task,
        context: WorkflowContext,
    ) -> Any: ...


@runtime_checkable
class ApprovalGate(Protocol):
    """Protocol for approval gating."""

    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalRequest: ...

    async def check_approval(
        self,
        request_id: str,
    ) -> ApprovalRequest: ...


@runtime_checkable
class ProgressListener(Protocol):
    """Protocol for progress monitoring."""

    async def on_progress(self, update: ProgressUpdate) -> None: ...


@runtime_checkable
class RecoveryHandler(Protocol):
    """Protocol for failure recovery."""

    async def handle_failure(
        self,
        task: Task,
        error: Exception,
        context: WorkflowContext,
    ) -> RecoveryAction: ...
