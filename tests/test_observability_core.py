"""Tests for observability.opentelemetry, prometheus, sentry, distributed_tracing."""

import asyncio
import pytest
from observability.opentelemetry import (
    OpenTelemetrySetup, FallbackTracer, TraceContextPropagator,
)
from observability.prometheus import PrometheusRegistry, PrometheusMetric
from observability.sentry_integration import SentryIntegration, categorize_exception
from observability.distributed_tracing import DistributedTracer
from observability.interfaces import (
    SpanKind, TraceStatus, TraceData, ErrorCategory, AlertSeverity,
)


class TestFallbackTracer:
    def test_start_trace(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op1")
        assert span.trace_id is not None
        assert span.operation_name == "op1"

    def test_start_span(self):
        tracer = FallbackTracer()
        parent = tracer.start_trace("parent")
        child = tracer.start_span("child", parent=parent)
        assert child.parent_span_id == parent.span_id
        assert child.trace_id == parent.trace_id

    def test_end_span(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op")
        tracer.end_span(span, TraceStatus.OK)
        assert span.end_time > 0
        assert span.status == TraceStatus.OK

    def test_set_attribute(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op")
        tracer.set_attribute(span, "key", "value")
        assert span.attributes["key"] == "value"

    def test_add_event(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op")
        tracer.add_event(span, "event1", {"k": "v"})
        assert len(span.events) == 1

    def test_finish_trace(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op")
        trace = tracer.finish_trace(span.trace_id)
        assert trace is not None
        assert trace.end_time > 0
        assert len(tracer.get_recent_traces()) == 1

    def test_get_trace_count(self):
        tracer = FallbackTracer()
        span = tracer.start_trace("op")
        counts = tracer.get_trace_count()
        assert counts["active"] == 1

    def test_finish_nonexistent(self):
        tracer = FallbackTracer()
        result = tracer.finish_trace("nonexistent")
        assert result is None


class TestTraceContextPropagator:
    def test_inject_headers(self):
        from observability.interfaces import SpanContext
        propagator = TraceContextPropagator()
        span = SpanContext(trace_id="abc123", span_id="def456")
        headers = propagator.inject_headers(span)
        assert "traceparent" in headers
        assert "abc123" in headers["traceparent"]

    def test_extract_context(self):
        propagator = TraceContextPropagator()
        headers = {"traceparent": "00-abc123-def456-01"}
        ctx = propagator.extract_context(headers)
        assert ctx is not None
        assert ctx["trace_id"] == "abc123"

    def test_extract_missing(self):
        propagator = TraceContextPropagator()
        ctx = propagator.extract_context({})
        assert ctx is None


class TestOpenTelemetrySetup:
    @pytest.mark.asyncio
    async def test_disabled(self):
        setup = OpenTelemetrySetup(enabled=False)
        await setup.initialize()
        assert setup.is_initialized is True

    @pytest.mark.asyncio
    async def test_no_otlp(self):
        setup = OpenTelemetrySetup(otlp_endpoint=None)
        await setup.initialize()
        assert setup.is_initialized is True

    @pytest.mark.asyncio
    async def test_shutdown(self):
        setup = OpenTelemetrySetup(enabled=False)
        await setup.initialize()
        await setup.shutdown()
        assert setup.is_initialized is False


class TestPrometheusRegistry:
    def test_counter(self):
        reg = PrometheusRegistry()
        counter = reg.counter("requests_total", "Total requests", ["method"])
        counter.inc(1, {"method": "GET"})
        assert counter.get_value({"method": "GET"}) == 1.0

    def test_gauge(self):
        reg = PrometheusRegistry()
        gauge = reg.gauge("connections", "Active connections")
        gauge.set(42)
        assert gauge.get_value() == 42.0

    def test_histogram(self):
        reg = PrometheusRegistry()
        hist = reg.histogram("latency_seconds", "Request latency")
        hist.observe(0.5)
        assert hist.get_value() == 0.5

    def test_render(self):
        reg = PrometheusRegistry()
        counter = reg.counter("test_total", "Test counter")
        counter.inc(5)
        output = reg.render()
        assert "test_total" in output
        assert "5.0" in output

    def test_metric_count(self):
        reg = PrometheusRegistry()
        reg.counter("a")
        reg.gauge("b")
        assert reg.get_metric_count() == 2

    def test_clear(self):
        reg = PrometheusRegistry()
        reg.counter("a")
        reg.clear()
        assert reg.get_metric_count() == 0

    def test_prometheus_metric_render(self):
        metric = PrometheusMetric("test_count", "counter", "Test")
        metric.inc(10)
        output = metric.to_prometheus()
        assert "# HELP test_count Test" in output
        assert "test_count 10.0" in output

    def test_prometheus_metric_labels(self):
        metric = PrometheusMetric("http_requests", "counter", "HTTP", ["method", "status"])
        metric.inc(1, {"method": "GET", "status": "200"})
        output = metric.to_prometheus()
        assert 'method="GET"' in output
        assert 'status="200"' in output


class TestSentryIntegration:
    @pytest.mark.asyncio
    async def test_disabled(self):
        sentry = SentryIntegration(enabled=False)
        await sentry.initialize()
        assert sentry.is_initialized is True

    @pytest.mark.asyncio
    async def test_no_dsn(self):
        sentry = SentryIntegration(dsn=None)
        await sentry.initialize()
        assert sentry.is_initialized is True

    def test_capture_exception_fallback(self):
        sentry = SentryIntegration(enabled=False)
        try:
            raise ValueError("test error")
        except ValueError as e:
            event_id = sentry.capture_exception(e, category=ErrorCategory.VALIDATION)
        assert event_id is not None
        assert sentry._error_count == 1

    def test_add_breadcrumb(self):
        sentry = SentryIntegration(enabled=False)
        sentry.add_breadcrumb("test message")
        assert sentry._breadcrumb_count == 1

    def test_get_stats(self):
        sentry = SentryIntegration(enabled=False, environment="test")
        stats = sentry.get_stats()
        assert stats["environment"] == "test"
        assert stats["enabled"] is False

    def test_get_error_history(self):
        sentry = SentryIntegration(enabled=False)
        try:
            raise RuntimeError("err")
        except RuntimeError as e:
            sentry.capture_exception(e)
        history = sentry.get_error_history()
        assert len(history) == 1


class TestCategorizeException:
    def test_auth(self):
        assert categorize_exception(PermissionError("denied")) == ErrorCategory.AUTHENTICATION

    def test_timeout(self):
        assert categorize_exception(TimeoutError("timed out")) == ErrorCategory.TIMEOUT

    def test_validation(self):
        assert categorize_exception(ValueError("bad")) == ErrorCategory.VALIDATION

    def test_unknown(self):
        assert categorize_exception(Exception("something")) == ErrorCategory.UNKNOWN


class TestDistributedTracer:
    def test_start_trace(self):
        tracer = DistributedTracer()
        span = tracer.start_trace("test_op")
        assert span.trace_id is not None
        assert span.operation_name == "test_op"

    def test_child_span(self):
        tracer = DistributedTracer()
        parent = tracer.start_trace("parent")
        child = tracer.start_child_span("child")
        assert child is not None
        assert child.parent_span_id == parent.span_id

    def test_end_span(self):
        tracer = DistributedTracer()
        span = tracer.start_trace("op")
        tracer.end_span(span, TraceStatus.OK)
        assert span.end_time > 0

    def test_inject_headers(self):
        tracer = DistributedTracer()
        span = tracer.start_trace("op")
        headers = tracer.inject_headers(span)
        assert "x-trace-id" in headers
        assert "traceparent" in headers

    def test_extract_headers(self):
        tracer = DistributedTracer()
        headers = {"x-trace-id": "abc123"}
        ctx = tracer.extract_headers(headers)
        assert ctx is not None
        assert ctx["trace_id"] == "abc123"

    def test_extract_traceparent(self):
        tracer = DistributedTracer()
        headers = {"traceparent": "00-abc123-def456-01"}
        ctx = tracer.extract_headers(headers)
        assert ctx is not None
        assert ctx["trace_id"] == "abc123"

    def test_finish_trace(self):
        tracer = DistributedTracer()
        span = tracer.start_trace("op")
        trace = tracer.finish_trace(span.trace_id)
        assert trace is not None
        assert trace.end_time > 0

    def test_get_recent_traces(self):
        tracer = DistributedTracer()
        span = tracer.start_trace("op")
        tracer.finish_trace(span.trace_id)
        traces = tracer.get_recent_traces()
        assert len(traces) == 1

    def test_get_stats(self):
        tracer = DistributedTracer()
        stats = tracer.get_stats()
        assert "active_traces" in stats
        assert "completed_traces" in stats

    def test_get_trace_nonexistent(self):
        tracer = DistributedTracer()
        assert tracer.get_trace("missing") is None
