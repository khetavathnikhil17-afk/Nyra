"""
Observability Interfaces — Enums, dataclasses, protocols.

Defines the contract for all observability subsystems:
tracing, metrics, logging, alerting, health checks.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Coroutine, Optional, Protocol, runtime_checkable


# ────────────────────────── Enums ──────────────────────────


class TraceStatus(Enum):
    OK = "ok"
    ERROR = "error"
    UNSET = "unset"


class SpanKind(Enum):
    INTERNAL = auto()
    SERVER = auto()
    CLIENT = auto()
    PRODUCER = auto()
    CONSUMER = auto()


class AlertSeverity(Enum):
    CRITICAL = auto()
    WARNING = auto()
    INFO = auto()
    DEBUG = auto()


class AlertState(Enum):
    PENDING = auto()
    FIRING = auto()
    RESOLVED = auto()
    SILENCED = auto()


class HealthStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class MetricKind(Enum):
    COUNTER = auto()
    GAUGE = auto()
    HISTOGRAM = auto()
    SUMMARY = auto()


class ErrorCategory(Enum):
    UNKNOWN = auto()
    VALIDATION = auto()
    AUTHENTICATION = auto()
    AUTHORIZATION = auto()
    NOT_FOUND = auto()
    RATE_LIMIT = auto()
    INTERNAL = auto()
    EXTERNAL = auto()
    TIMEOUT = auto()
    LLM_ERROR = auto()
    TOOL_ERROR = auto()
    DATABASE_ERROR = auto()


class LLMProvider(Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    AZURE = "azure"
    LOCAL = "local"
    UNKNOWN = "unknown"


# ────────────────────────── Dataclasses ──────────────────────────


@dataclass
class SpanContext:
    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    service_name: str = "nyra"
    operation_name: str = ""
    kind: SpanKind = SpanKind.INTERNAL
    status: TraceStatus = TraceStatus.UNSET
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    status_message: str = ""

    @property
    def duration_ms(self) -> float:
        if self.end_time == 0:
            return (time.time() - self.start_time) * 1000
        return (self.end_time - self.start_time) * 1000


@dataclass
class TraceData:
    trace_id: str
    spans: list[SpanContext] = field(default_factory=list)
    service_name: str = "nyra"
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        if self.end_time == 0:
            return (time.time() - self.start_time) * 1000
        return (self.end_time - self.start_time) * 1000

    @property
    def span_count(self) -> int:
        return len(self.spans)

    @property
    def error_count(self) -> int:
        return sum(1 for s in self.spans if s.status == TraceStatus.ERROR)


@dataclass
class MetricPoint:
    name: str
    kind: MetricKind
    value: float
    timestamp: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    help_text: str = ""


@dataclass
class AlertRule:
    name: str
    condition: str
    threshold: float
    severity: AlertSeverity = AlertSeverity.WARNING
    duration_seconds: float = 60.0
    labels: dict[str, str] = field(default_factory=dict)
    annotations: dict[str, str] = field(default_factory=dict)
    enabled: bool = True

    def evaluate(self, current_value: float) -> bool:
        if ">" in self.condition:
            return current_value > self.threshold
        if "<" in self.condition:
            return current_value < self.threshold
        if ">=" in self.condition:
            return current_value >= self.threshold
        if "<=" in self.condition:
            return current_value <= self.threshold
        if "==" in self.condition:
            return current_value == self.threshold
        return False


@dataclass
class AlertInstance:
    rule_name: str
    state: AlertState = AlertState.PENDING
    severity: AlertSeverity = AlertSeverity.WARNING
    current_value: float = 0.0
    threshold: float = 0.0
    started_at: float = field(default_factory=time.time)
    resolved_at: float = 0.0
    message: str = ""
    labels: dict[str, str] = field(default_factory=dict)

    @property
    def duration_seconds(self) -> float:
        if self.resolved_at > 0:
            return self.resolved_at - self.started_at
        return time.time() - self.started_at


@dataclass
class HealthCheckResult:
    name: str
    status: HealthStatus = HealthStatus.UNKNOWN
    message: str = ""
    duration_ms: float = 0.0
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMUsageRecord:
    request_id: str
    model: str
    provider: LLMProvider = LLMProvider.UNKNOWN
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    cached: bool = False
    timestamp: float = field(default_factory=time.time)
    user_id: str | None = None
    session_id: str | None = None
    status: str = "success"
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolInvocationRecord:
    tool_name: str
    invocation_id: str
    arguments_hash: str = ""
    success: bool = True
    latency_ms: float = 0.0
    error: str | None = None
    timestamp: float = field(default_factory=time.time)
    user_id: str | None = None
    cached: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class APIRequestRecord:
    method: str
    path: str
    status_code: int
    latency_ms: float
    request_size: int = 0
    response_size: int = 0
    user_id: str | None = None
    trace_id: str | None = None
    timestamp: float = field(default_factory=time.time)
    error_category: ErrorCategory | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DatabaseQueryRecord:
    query: str
    duration_ms: float
    success: bool = True
    rows_affected: int = 0
    error: str | None = None
    timestamp: float = field(default_factory=time.time)
    connection_pool_wait_ms: float = 0.0
    operation: str = "unknown"


@dataclass
class MemoryOperationRecord:
    operation: str
    duration_ms: float
    success: bool = True
    result_count: int = 0
    cache_hit: bool = False
    error: str | None = None
    timestamp: float = field(default_factory=time.time)
    user_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class StatusPageData:
    status: HealthStatus = HealthStatus.HEALTHY
    version: str = ""
    uptime_seconds: float = 0.0
    components: dict[str, HealthCheckResult] = field(default_factory=dict)
    incident: str | None = None
    last_updated: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "version": self.version,
            "uptime_seconds": self.uptime_seconds,
            "components": {
                name: {"status": r.status.value, "message": r.message}
                for name, r in self.components.items()
            },
            "incident": self.incident,
            "last_updated": self.last_updated,
        }


# ────────────────────────── Protocols ──────────────────────────


@runtime_checkable
class Tracer(Protocol):
    def start_span(self, name: str, **kwargs: Any) -> SpanContext: ...
    def end_span(self, span: SpanContext) -> None: ...
    def set_attribute(self, span: SpanContext, key: str, value: Any) -> None: ...
    def add_event(self, span: SpanContext, name: str, attributes: dict[str, Any] | None = None) -> None: ...


@runtime_checkable
class MetricsExporter(Protocol):
    def export(self, metrics: list[MetricPoint]) -> None: ...
    def get_content_type(self) -> str: ...


@runtime_checkable
class AlertEvaluator(Protocol):
    def evaluate(self, rule: AlertRule, current_value: float) -> AlertInstance | None: ...


@runtime_checkable
class HealthChecker(Protocol):
    async def check(self) -> HealthCheckResult: ...
    def get_name(self) -> str: ...
