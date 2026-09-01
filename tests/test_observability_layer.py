"""
Tests for Observability Layer — Metrics, Health, Diagnostics, Tracing, Logging, Shutdown.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ────────────────────────── System Metrics ──────────────────────────


class TestSystemMetricsCollector:
    """Tests for SystemMetricsCollector."""

    def test_uptime_positive(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        assert collector.get_process_uptime() >= 0

    def test_memory_usage_returns_dict(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        mem = collector.get_memory_usage()
        assert isinstance(mem, dict)
        assert "rss_mb" in mem

    def test_thread_count_positive(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        assert collector.get_thread_count() > 0

    def test_cpu_usage_returns_dict(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        cpu = collector.get_cpu_usage()
        assert isinstance(cpu, dict)
        assert "percent" in cpu
        assert "count" in cpu

    def test_get_all_metrics(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        metrics = collector.get_all_metrics()
        assert "uptime_seconds" in metrics
        assert "pid" in metrics
        assert "thread_count" in metrics
        assert "memory" in metrics
        assert "cpu" in metrics

    def test_python_version(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        version = collector.get_python_version()
        assert "." in version

    def test_os_info(self):
        from observability.system_metrics import SystemMetricsCollector
        collector = SystemMetricsCollector()
        info = collector.get_os_info()
        assert "system" in info
        assert "python_version" in info


# ────────────────────────── Structured Logging ──────────────────────────


class TestStructuredLogging:
    """Tests for structured JSON logging."""

    def test_json_formatter(self):
        from observability.structured_logging import StructuredJSONFormatter
        formatter = StructuredJSONFormatter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=1, msg="test message", args=(), exc_info=None,
        )
        output = formatter.format(record)
        parsed = json.loads(output)
        assert parsed["level"] == "INFO"
        assert parsed["message"] == "test message"

    def test_request_id_context(self):
        from observability.structured_logging import (
            set_request_id, get_request_id, _request_id,
        )
        _request_id.set("")
        set_request_id("req-123")
        assert get_request_id() == "req-123"
        _request_id.set("")

    def test_user_id_context(self):
        from observability.structured_logging import (
            set_user_id, get_user_id, _user_id,
        )
        _user_id.set("")
        set_user_id("user-456")
        assert get_user_id() == "user-456"
        _user_id.set("")

    def test_trace_id_context(self):
        from observability.structured_logging import (
            set_trace_id, get_trace_id, _trace_id,
        )
        _trace_id.set("")
        set_trace_id("trace-789")
        assert get_trace_id() == "trace-789"
        _trace_id.set("")

    def test_structured_logger(self):
        from observability.structured_logging import StructuredLogger
        logger = StructuredLogger("test.structured")
        # Should not raise
        logger.info("test message")
        logger.debug("debug message")
        logger.warning("warning message")

    def test_setup_structured_logging(self):
        from observability.structured_logging import setup_structured_logging
        # Should not raise
        setup_structured_logging(level=logging.DEBUG, json_format=True)
        setup_structured_logging(level=logging.INFO, json_format=False)


# ────────────────────────── Prometheus Registry ──────────────────────────


class TestPrometheusRegistry:
    """Tests for Prometheus registry."""

    def test_counter(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        counter = registry.counter("test_counter", "A test counter")
        counter.inc()
        counter.inc(2.0)
        assert counter.get_value() == 3.0

    def test_gauge(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        gauge = registry.gauge("test_gauge", "A test gauge")
        gauge.set(42.0)
        assert gauge.get_value() == 42.0
        gauge.inc(8.0)
        assert gauge.get_value() == 50.0
        gauge.dec(10.0)
        assert gauge.get_value() == 40.0

    def test_histogram(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        hist = registry.histogram("test_hist", "A test histogram")
        hist.observe(0.5)
        hist.observe(1.0)
        assert hist.get_value() == 1.0

    def test_render(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        counter = registry.counter("render_test", "Render test")
        counter.inc()
        output = registry.render()
        assert "render_test" in output
        assert "# HELP" in output
        assert "# TYPE" in output

    def test_metric_count(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        registry.counter("c1")
        registry.gauge("g1")
        assert registry.get_metric_count() == 2

    def test_label_support(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        counter = registry.counter("labeled_counter", "test", label_names=["method", "status"])
        counter.inc(labels={"method": "GET", "status": "200"})
        counter.inc(labels={"method": "POST", "status": "201"})
        output = registry.render()
        assert 'method="GET"' in output
        assert 'status="201"' in output

    def test_clear_and_reset(self):
        from observability.prometheus import PrometheusRegistry
        registry = PrometheusRegistry()
        registry.counter("to_clear")
        assert registry.get_metric_count() == 1
        registry.clear()
        assert registry.get_metric_count() == 0
        registry.counter("after_reset")
        assert registry.get_metric_count() == 1


# ────────────────────────── Health Checks ──────────────────────────


class TestHealthChecks:
    """Tests for health check registry."""

    @pytest.mark.asyncio
    async def test_register_and_run(self):
        from observability.health_checks import HealthCheckRegistry
        from observability.interfaces import HealthCheckResult, HealthStatus

        async def ok_check():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY, message="OK")

        registry = HealthCheckRegistry()
        registry.register("test", ok_check)
        results = await registry.run_all()
        assert "test" in results
        assert results["test"].status == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_aggregate_status_healthy(self):
        from observability.health_checks import HealthCheckRegistry
        from observability.interfaces import HealthCheckResult, HealthStatus

        async def ok_check():
            return HealthCheckResult(name="ok", status=HealthStatus.HEALTHY, message="OK")

        registry = HealthCheckRegistry()
        registry.register("ok", ok_check)
        await registry.run_all()
        assert registry.get_aggregate_status() == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_aggregate_status_unhealthy_critical(self):
        from observability.health_checks import HealthCheckRegistry
        from observability.interfaces import HealthCheckResult, HealthStatus

        async def fail_check():
            return HealthCheckResult(name="fail", status=HealthStatus.UNHEALTHY, message="FAIL")

        registry = HealthCheckRegistry()
        registry.register("fail", fail_check, critical=True)
        await registry.run_all()
        assert registry.get_aggregate_status() == HealthStatus.UNHEALTHY

    @pytest.mark.asyncio
    async def test_timeout_handling(self):
        from observability.health_checks import HealthCheckRegistry
        from observability.interfaces import HealthCheckResult, HealthStatus

        async def slow_check():
            await asyncio.sleep(10)
            return HealthCheckResult(name="slow", status=HealthStatus.HEALTHY)

        registry = HealthCheckRegistry()
        registry.register("slow", slow_check, timeout_seconds=0.1)
        result = await registry.run_check("slow")
        assert result.status == HealthStatus.UNHEALTHY

    @pytest.mark.asyncio
    async def test_default_database_check(self):
        from observability.health_checks import default_database_check
        # This may fail if no DB is running, but should not raise
        result = await default_database_check()
        assert result.name == "database"

    @pytest.mark.asyncio
    async def test_default_cache_check(self):
        from observability.health_checks import default_cache_check
        result = await default_cache_check()
        assert result.name == "cache"

    def test_uptime(self):
        from observability.health_checks import HealthCheckRegistry
        registry = HealthCheckRegistry()
        assert registry.get_uptime() >= 0

    def test_check_names(self):
        from observability.health_checks import HealthCheckRegistry
        from observability.interfaces import HealthCheckResult, HealthStatus

        async def ok():
            return HealthCheckResult(name="x", status=HealthStatus.HEALTHY)

        registry = HealthCheckRegistry()
        registry.register("a", ok)
        registry.register("b", ok)
        assert set(registry.get_check_names()) == {"a", "b"}


# ────────────────────────── Metrics Collector ──────────────────────────


class TestMetricsCollector:
    """Tests for MetricsCollector."""

    def test_render_metrics(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        output = collector.render_metrics()
        assert "nyra_http_requests_total" in output
        assert "nyra_process_uptime_seconds" in output

    def test_record_request(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.record_request("GET", "/test", 200, 0.1)
        output = collector.render_metrics()
        assert "nyra_http_requests_total" in output

    def test_active_requests(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.inc_active_requests()
        collector.inc_active_requests()
        collector.dec_active_requests()
        output = collector.render_metrics()
        assert "nyra_http_requests_active" in output

    def test_websocket_sessions(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.set_websocket_count(5)
        assert collector._websocket_count == 5

    def test_voice_sessions(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.set_voice_session_count(3)
        assert collector._voice_session_count == 3

    def test_record_ai_inference(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.record_ai_inference(0.5)
        output = collector.render_metrics()
        assert "nyra_ai_inference_duration_seconds" in output

    def test_record_conversation(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.record_conversation()
        output = collector.render_metrics()
        assert "nyra_conversations_total" in output

    def test_record_tokens(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        collector.record_tokens(100, "prompt")
        output = collector.render_metrics()
        assert "nyra_tokens_total" in output

    def test_dashboard_data(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        data = collector.get_dashboard_data()
        assert "timestamp" in data
        assert "uptime_seconds" in data
        assert "system" in data

    def test_get_stats(self):
        from observability.metrics_collector import MetricsCollector
        collector = MetricsCollector()
        stats = collector.get_stats()
        assert "metrics_count" in stats
        assert "uptime_seconds" in stats


# ────────────────────────── Diagnostics ──────────────────────────


class TestDiagnostics:
    """Tests for DiagnosticsCollector."""

    @pytest.mark.asyncio
    async def test_collect(self):
        from observability.diagnostics import DiagnosticsCollector
        collector = DiagnosticsCollector()
        diagnostics = await collector.collect()
        assert "timestamp" in diagnostics
        assert "version" in diagnostics
        assert "uptime_seconds" in diagnostics
        assert "python" in diagnostics
        assert "system" in diagnostics
        assert "modules" in diagnostics
        assert "threads" in diagnostics

    def test_register_module(self):
        from observability.diagnostics import DiagnosticsCollector
        collector = DiagnosticsCollector()
        collector.register_module("test_module", {"status": "ok"})
        assert "test_module" in collector._registered_modules

    def test_websocket_sessions(self):
        from observability.diagnostics import DiagnosticsCollector
        collector = DiagnosticsCollector()
        collector.set_websocket_sessions({"s1": {}, "s2": {}})
        assert len(collector._websocket_sessions) == 2


# ────────────────────────── Graceful Shutdown ──────────────────────────


class TestGracefulShutdown:
    """Tests for GracefulShutdownManager."""

    @pytest.mark.asyncio
    async def test_shutdown_hooks_called(self):
        from observability.graceful_shutdown import GracefulShutdownManager
        manager = GracefulShutdownManager()
        called = []

        async def hook1():
            called.append("hook1")

        async def hook2():
            called.append("hook2")

        manager.register("hook1", hook1, priority=20.0)
        manager.register("hook2", hook2, priority=10.0)

        result = await manager.shutdown(timeout=5.0)
        assert result["status"] == "completed"
        assert called == ["hook2", "hook1"]

    @pytest.mark.asyncio
    async def test_shutdown_timeout(self):
        from observability.graceful_shutdown import GracefulShutdownManager
        manager = GracefulShutdownManager()

        async def slow_hook():
            await asyncio.sleep(10)

        manager.register("slow", slow_hook, priority=10.0)
        result = await manager.shutdown(timeout=0.1)
        assert "slow" in result
        assert result["slow"] == "timeout"

    @pytest.mark.asyncio
    async def test_shutdown_error_handling(self):
        from observability.graceful_shutdown import GracefulShutdownManager
        manager = GracefulShutdownManager()

        async def failing_hook():
            raise RuntimeError("test error")

        manager.register("failing", failing_hook, priority=10.0)
        result = await manager.shutdown(timeout=5.0)
        assert "failing" in result
        assert "error" in str(result["failing"])

    def test_is_shutting_down(self):
        from observability.graceful_shutdown import GracefulShutdownManager
        manager = GracefulShutdownManager()
        assert not manager.is_shutting_down


# ────────────────────────── Startup Banner ──────────────────────────


class TestStartupBanner:
    """Tests for startup banner."""

    def test_print_startup_banner(self):
        from observability.startup_banner import print_startup_banner
        banner = print_startup_banner(
            version="1.0.0",
            environment="test",
            db_ok=True,
            redis_ok=False,
            modules=["auth", "brain"],
        )
        assert "1.0.0" in banner
        assert "test" in banner
        assert "auth" in banner

    def test_print_shutdown_banner(self):
        from observability.startup_banner import print_shutdown_banner
        banner = print_shutdown_banner(version="1.0.0")
        assert "1.0.0" in banner
        assert "shutting down" in banner


# ────────────────────────── Interfaces ──────────────────────────


class TestInterfaces:
    """Tests for observability interfaces and dataclasses."""

    def test_health_check_result(self):
        from observability.interfaces import HealthCheckResult, HealthStatus
        result = HealthCheckResult(
            name="test",
            status=HealthStatus.HEALTHY,
            message="OK",
            duration_ms=1.5,
        )
        assert result.name == "test"
        assert result.status == HealthStatus.HEALTHY

    def test_health_status_values(self):
        from observability.interfaces import HealthStatus
        assert HealthStatus.HEALTHY.value == "healthy"
        assert HealthStatus.DEGRADED.value == "degraded"
        assert HealthStatus.UNHEALTHY.value == "unhealthy"
        assert HealthStatus.UNKNOWN.value == "unknown"

    def test_span_context(self):
        from observability.interfaces import SpanContext, SpanKind, TraceStatus
        ctx = SpanContext(
            trace_id="t1",
            span_id="s1",
            operation_name="test",
            kind=SpanKind.SERVER,
        )
        assert ctx.trace_id == "t1"
        assert ctx.status == TraceStatus.UNSET

    def test_status_page_data(self):
        from observability.interfaces import StatusPageData, HealthStatus
        data = StatusPageData(
            status=HealthStatus.HEALTHY,
            version="1.0.0",
            uptime_seconds=100.0,
        )
        d = data.to_dict()
        assert d["status"] == "healthy"
        assert d["version"] == "1.0.0"

    def test_alert_rule_evaluate(self):
        from observability.interfaces import AlertRule, AlertSeverity
        rule = AlertRule(
            name="high_latency",
            condition=">",
            threshold=1.0,
            severity=AlertSeverity.WARNING,
        )
        assert rule.evaluate(2.0) is True
        assert rule.evaluate(0.5) is False
        assert rule.evaluate(1.0) is False


# ────────────────────────── API Routes (Integration) ──────────────────────────


class TestHealthRoutes:
    """Tests for health API routes."""

    @pytest.mark.asyncio
    async def test_health_endpoint(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "nyra"

    @pytest.mark.asyncio
    async def test_liveness_endpoint(self, client):
        response = await client.get("/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"

    @pytest.mark.asyncio
    async def test_readiness_endpoint(self, client):
        response = await client.get("/health/ready")
        # May return 503 if health registry not initialized
        assert response.status_code in (200, 503)


class TestMetricsRoutes:
    """Tests for metrics API routes."""

    @pytest.mark.asyncio
    async def test_metrics_endpoint(self, client):
        response = await client.get("/metrics")
        # May return 503 if metrics collector not initialized
        assert response.status_code in (200, 503)
        if response.status_code == 200:
            assert "text/plain" in response.headers.get("content-type", "")
