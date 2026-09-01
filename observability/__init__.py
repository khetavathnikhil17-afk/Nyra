"""
Observability & Monitoring Framework for Nyra.

Provides complete observability infrastructure:
- OpenTelemetry distributed tracing
- Prometheus metrics exposition
- Sentry error tracking
- AI/LLM request tracing and cost tracking
- Memory, tool, API, and database metrics
- Health check system
- Status dashboard
- Alerting with configurable rules
"""

from observability.interfaces import (
    TraceStatus,
    SpanKind,
    AlertSeverity,
    AlertState,
    HealthStatus,
    MetricKind,
    ErrorCategory,
    LLMProvider,
    SpanContext,
    TraceData,
    MetricPoint,
    AlertRule,
    AlertInstance,
    HealthCheckResult,
    LLMUsageRecord,
    ToolInvocationRecord,
    APIRequestRecord,
    DatabaseQueryRecord,
    MemoryOperationRecord,
    StatusPageData,
)
from observability.opentelemetry import (
    OpenTelemetrySetup,
    FallbackTracer,
    TraceContextPropagator,
)
from observability.prometheus import PrometheusRegistry, PrometheusMetric
from observability.sentry_integration import SentryIntegration, categorize_exception
from observability.distributed_tracing import DistributedTracer, TraceContextManager
from observability.ai_tracing import AITracer, AITracingMiddleware, MODEL_COSTS
from observability.memory_metrics import MemoryMetricsCollector
from observability.tool_metrics import ToolMetricsCollector
from observability.api_metrics import APIMetricsCollector
from observability.database_metrics import DatabaseMetricsCollector
from observability.llm_cost_tracker import LLMCostTracker
from observability.health_checks import (
    HealthCheckRegistry,
    HealthCheck,
    default_database_check,
    default_cache_check,
)
from observability.status_dashboard import StatusDashboard
from observability.alerting import AlertManager, create_default_alert_manager
from observability.middleware import ObservabilityMiddleware

__all__ = [
    # Enums
    "TraceStatus", "SpanKind", "AlertSeverity", "AlertState",
    "HealthStatus", "MetricKind", "ErrorCategory", "LLMProvider",
    # Dataclasses
    "SpanContext", "TraceData", "MetricPoint", "AlertRule", "AlertInstance",
    "HealthCheckResult", "LLMUsageRecord", "ToolInvocationRecord",
    "APIRequestRecord", "DatabaseQueryRecord", "MemoryOperationRecord",
    "StatusPageData",
    # OpenTelemetry
    "OpenTelemetrySetup", "FallbackTracer", "TraceContextPropagator",
    # Prometheus
    "PrometheusRegistry", "PrometheusMetric",
    # Sentry
    "SentryIntegration", "categorize_exception",
    # Distributed Tracing
    "DistributedTracer", "TraceContextManager",
    # AI Tracing
    "AITracer", "AITracingMiddleware", "MODEL_COSTS",
    # Metrics Collectors
    "MemoryMetricsCollector", "ToolMetricsCollector",
    "APIMetricsCollector", "DatabaseMetricsCollector",
    # LLM Cost
    "LLMCostTracker",
    # Health
    "HealthCheckRegistry", "HealthCheck",
    "default_database_check", "default_cache_check",
    # Status
    "StatusDashboard",
    # Alerting
    "AlertManager", "create_default_alert_manager",
    # Middleware
    "ObservabilityMiddleware",
]
