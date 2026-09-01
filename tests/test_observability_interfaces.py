"""Tests for observability.interfaces — enums, dataclasses, protocols."""

import time
from observability.interfaces import (
    TraceStatus, SpanKind, AlertSeverity, AlertState, HealthStatus,
    MetricKind, ErrorCategory, LLMProvider,
    SpanContext, TraceData, MetricPoint, AlertRule, AlertInstance,
    HealthCheckResult, LLMUsageRecord, ToolInvocationRecord,
    APIRequestRecord, DatabaseQueryRecord, MemoryOperationRecord,
    StatusPageData,
)


class TestEnums:
    def test_trace_status(self):
        assert TraceStatus.OK.value == "ok"
        assert TraceStatus.ERROR.value == "error"

    def test_alert_severity(self):
        assert AlertSeverity.CRITICAL.value < AlertSeverity.WARNING.value

    def test_health_status(self):
        assert HealthStatus.HEALTHY.value == "healthy"
        assert HealthStatus.UNHEALTHY.value == "unhealthy"

    def test_error_category(self):
        assert ErrorCategory.AUTHENTICATION.name == "AUTHENTICATION"
        assert ErrorCategory.LLM_ERROR.name == "LLM_ERROR"

    def test_llm_provider(self):
        assert LLMProvider.OPENAI.value == "openai"
        assert LLMProvider.ANTHROPIC.value == "anthropic"


class TestSpanContext:
    def test_creation(self):
        span = SpanContext(trace_id="t1", span_id="s1")
        assert span.trace_id == "t1"
        assert span.status == TraceStatus.UNSET

    def test_duration(self):
        span = SpanContext(trace_id="t1", span_id="s1", start_time=time.time() - 1)
        assert span.duration_ms >= 1000

    def test_with_end_time(self):
        now = time.time()
        span = SpanContext(trace_id="t1", span_id="s1", start_time=now - 1, end_time=now)
        assert 900 < span.duration_ms < 1100


class TestTraceData:
    def test_empty(self):
        trace = TraceData(trace_id="t1")
        assert trace.span_count == 0
        assert trace.error_count == 0

    def test_with_spans(self):
        trace = TraceData(trace_id="t1")
        trace.spans.append(SpanContext(trace_id="t1", span_id="s1"))
        trace.spans.append(SpanContext(trace_id="t1", span_id="s2", status=TraceStatus.ERROR))
        assert trace.span_count == 2
        assert trace.error_count == 1


class TestAlertRule:
    def test_evaluate_above(self):
        rule = AlertRule(name="test", condition=">", threshold=100)
        assert rule.evaluate(150) is True
        assert rule.evaluate(50) is False

    def test_evaluate_below(self):
        rule = AlertRule(name="test", condition="<", threshold=100)
        assert rule.evaluate(50) is True
        assert rule.evaluate(150) is False

    def test_evaluate_equals(self):
        rule = AlertRule(name="test", condition="==", threshold=100)
        assert rule.evaluate(100) is True
        assert rule.evaluate(101) is False

    def test_disabled(self):
        rule = AlertRule(name="test", condition=">", threshold=100, enabled=False)
        assert rule.enabled is False


class TestAlertInstance:
    def test_duration(self):
        instance = AlertInstance(rule_name="test", started_at=time.time() - 5)
        assert instance.duration_seconds >= 4

    def test_resolved_duration(self):
        now = time.time()
        instance = AlertInstance(rule_name="test", started_at=now - 10, resolved_at=now - 2)
        assert 7 < instance.duration_seconds < 9


class TestHealthCheckResult:
    def test_creation(self):
        result = HealthCheckResult(name="db", status=HealthStatus.HEALTHY)
        assert result.name == "db"
        assert result.status == HealthStatus.HEALTHY


class TestLLMUsageRecord:
    def test_defaults(self):
        record = LLMUsageRecord(request_id="r1", model="gpt-4")
        assert record.total_tokens == 0
        assert record.cost_usd == 0.0


class TestToolInvocationRecord:
    def test_defaults(self):
        record = ToolInvocationRecord(tool_name="weather", invocation_id="i1")
        assert record.success is True
        assert record.latency_ms == 0.0


class TestAPIRequestRecord:
    def test_defaults(self):
        record = APIRequestRecord(method="GET", path="/api/test", status_code=200, latency_ms=50)
        assert record.method == "GET"
        assert record.status_code == 200


class TestStatusPageData:
    def test_to_dict(self):
        page = StatusPageData(status=HealthStatus.HEALTHY, version="1.0")
        d = page.to_dict()
        assert d["status"] == "healthy"
        assert d["version"] == "1.0"
