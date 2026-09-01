"""Tests for observability.llm_cost_tracker, health_checks, status_dashboard, alerting."""

import asyncio
import time
import pytest
from observability.llm_cost_tracker import LLMCostTracker
from observability.health_checks import HealthCheckRegistry, HealthCheck
from observability.status_dashboard import StatusDashboard
from observability.alerting import AlertManager, AlertRule, AlertSeverity, AlertState, create_default_alert_manager
from observability.interfaces import HealthCheckResult, HealthStatus, AlertInstance


class TestLLMCostTracker:
    def test_record_usage(self):
        tracker = LLMCostTracker(daily_budget_usd=100)
        record = tracker.record_usage("gpt-4", 1000, 500, user_id="u1")
        assert record.total_tokens == 1500
        assert record.cost_usd > 0

    def test_cost_summary(self):
        tracker = LLMCostTracker(daily_budget_usd=100)
        tracker.record_usage("gpt-4", 1000, 500)
        summary = tracker.get_cost_summary()
        assert summary["daily_cost_usd"] > 0
        assert summary["daily_budget_usd"] == 100

    def test_budget_alert(self):
        tracker = LLMCostTracker(daily_budget_usd=1.0, alert_threshold_percent=50)
        tracker.record_usage("gpt-4", 50000, 50000)
        alerts = tracker.get_alerts()
        assert len(alerts) > 0

    def test_user_costs(self):
        tracker = LLMCostTracker(daily_budget_usd=1000)
        tracker.record_usage("gpt-4", 1000, 500, user_id="u1")
        tracker.record_usage("gpt-4", 1000, 500, user_id="u2")
        costs = tracker.get_user_costs()
        assert len(costs) == 2

    def test_model_costs(self):
        tracker = LLMCostTracker(daily_budget_usd=1000)
        tracker.record_usage("gpt-4", 1000, 500)
        tracker.record_usage("claude-3-sonnet", 1000, 500)
        costs = tracker.get_model_costs()
        assert "gpt-4" in costs

    def test_stats(self):
        tracker = LLMCostTracker()
        tracker.record_usage("gpt-4", 100, 50)
        stats = tracker.get_stats()
        assert stats["total_requests"] == 1
        assert stats["total_tokens"] == 150

    def test_clear_alerts(self):
        tracker = LLMCostTracker(daily_budget_usd=0.001)
        tracker.record_usage("gpt-4", 100000, 100000)
        tracker.clear_alerts()
        assert len(tracker.get_alerts()) == 0


class TestHealthCheckRegistry:
    @pytest.mark.asyncio
    async def test_register_and_run(self):
        registry = HealthCheckRegistry()

        async def ok_check():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY, message="OK")

        registry.register("test", ok_check)
        results = await registry.run_all()
        assert "test" in results
        assert results["test"].status == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_failing_check(self):
        registry = HealthCheckRegistry()

        async def fail_check():
            return HealthCheckResult(name="fail", status=HealthStatus.UNHEALTHY, message="down")

        registry.register("fail", fail_check)
        results = await registry.run_all()
        assert results["fail"].status == HealthStatus.UNHEALTHY

    @pytest.mark.asyncio
    async def test_aggregate_status(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="ok", status=HealthStatus.HEALTHY)

        registry.register("ok", ok)
        await registry.run_all()
        assert registry.get_aggregate_status() == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_aggregate_unhealthy(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="ok", status=HealthStatus.HEALTHY)

        async def bad():
            return HealthCheckResult(name="bad", status=HealthStatus.UNHEALTHY)

        registry.register("ok", ok)
        registry.register("bad", bad, critical=True)
        await registry.run_all()
        assert registry.get_aggregate_status() == HealthStatus.UNHEALTHY

    @pytest.mark.asyncio
    async def test_run_check(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="ok", status=HealthStatus.HEALTHY)

        registry.register("ok", ok)
        result = await registry.run_check("ok")
        assert result is not None
        assert result.status == HealthStatus.HEALTHY

    def test_get_check_names(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="ok", status=HealthStatus.HEALTHY)

        registry.register("db", ok)
        registry.register("cache", ok)
        names = registry.get_check_names()
        assert "db" in names
        assert "cache" in names

    def test_uptime(self):
        registry = HealthCheckRegistry()
        assert registry.get_uptime() >= 0

    @pytest.mark.asyncio
    async def test_timeout_check(self):
        registry = HealthCheckRegistry()

        async def slow_check():
            await asyncio.sleep(10)
            return HealthCheckResult(name="slow", status=HealthStatus.HEALTHY)

        registry.register("slow", slow_check, timeout_seconds=0.1)
        result = await registry.run_check("slow")
        assert result.status == HealthStatus.UNHEALTHY

    def test_sync_register(self):
        registry = HealthCheckRegistry()
        registry.register_sync("sync_check", lambda: HealthCheckResult(name="sync", status=HealthStatus.HEALTHY))
        assert "sync_check" in registry.get_check_names()


class TestStatusDashboard:
    @pytest.mark.asyncio
    async def test_get_status(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY)

        registry.register("test", ok)
        await registry.run_all()
        dashboard = StatusDashboard(registry, version="1.0")
        status = dashboard.get_status()
        assert status.version == "1.0"
        assert status.status == HealthStatus.HEALTHY

    @pytest.mark.asyncio
    async def test_public_status(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY)

        registry.register("test", ok)
        await registry.run_all()
        dashboard = StatusDashboard(registry)
        public = dashboard.get_public_status()
        assert "status" in public
        assert "components" in public

    @pytest.mark.asyncio
    async def test_detailed_status(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY, message="fine")

        registry.register("test", ok)
        await registry.run_all()
        dashboard = StatusDashboard(registry)
        detailed = dashboard.get_detailed_status()
        assert "components" in detailed

    def test_set_incident(self):
        registry = HealthCheckRegistry()
        dashboard = StatusDashboard(registry)
        dashboard.set_incident("Degraded performance")
        status = dashboard.get_status()
        assert status.incident == "Degraded performance"

    @pytest.mark.asyncio
    async def test_uptime_percentage(self):
        registry = HealthCheckRegistry()

        async def ok():
            return HealthCheckResult(name="test", status=HealthStatus.HEALTHY)

        registry.register("test", ok)
        await registry.run_all()
        dashboard = StatusDashboard(registry)
        for _ in range(10):
            dashboard.record_uptime_snapshot()
        pct = dashboard.get_uptime_percentage()
        assert pct == 100.0


class TestAlertManager:
    def test_add_rule(self):
        manager = AlertManager()
        rule = AlertRule(name="test", condition=">", threshold=100)
        manager.add_rule(rule)
        assert manager.get_rule("test") is not None

    def test_remove_rule(self):
        manager = AlertManager()
        rule = AlertRule(name="test", condition=">", threshold=100)
        manager.add_rule(rule)
        assert manager.remove_rule("test") is True
        assert manager.get_rule("test") is None

    def test_evaluate_firing(self):
        manager = AlertManager()
        rule = AlertRule(name="high_latency", condition=">", threshold=200)
        manager.add_rule(rule)
        instance = manager.evaluate("high_latency", 250)
        assert instance is not None
        assert instance.state == AlertState.FIRING

    def test_evaluate_not_firing(self):
        manager = AlertManager()
        rule = AlertRule(name="high_latency", condition=">", threshold=200)
        manager.add_rule(rule)
        instance = manager.evaluate("high_latency", 100)
        assert instance is None

    def test_evaluate_resolved(self):
        manager = AlertManager()
        rule = AlertRule(name="high_latency", condition=">", threshold=200)
        manager.add_rule(rule)
        manager.evaluate("high_latency", 250)
        instance = manager.evaluate("high_latency", 100)
        assert instance is not None
        assert instance.state == AlertState.RESOLVED

    def test_silence(self):
        manager = AlertManager()
        rule = AlertRule(name="test", condition=">", threshold=100)
        manager.add_rule(rule)
        manager.silence("test", 60)
        instance = manager.evaluate("test", 200)
        assert instance is None

    def test_evaluate_all(self):
        manager = AlertManager()
        manager.add_rule(AlertRule(name="a", condition=">", threshold=10))
        manager.add_rule(AlertRule(name="b", condition="<", threshold=5))
        results = manager.evaluate_all({"a": 20, "b": 3})
        assert len(results) == 2

    def test_active_alerts(self):
        manager = AlertManager()
        manager.add_rule(AlertRule(name="a", condition=">", threshold=10))
        manager.evaluate("a", 20)
        active = manager.get_active_alerts()
        assert len(active) == 1

    def test_history(self):
        manager = AlertManager()
        manager.add_rule(AlertRule(name="a", condition=">", threshold=10))
        manager.evaluate("a", 20)
        manager.evaluate("a", 5)
        history = manager.get_history()
        assert len(history) == 2

    def test_stats(self):
        manager = AlertManager()
        manager.add_rule(AlertRule(name="a", condition=">", threshold=10))
        stats = manager.get_stats()
        assert stats["total_rules"] == 1

    def test_disabled_rule(self):
        manager = AlertManager()
        manager.add_rule(AlertRule(name="a", condition=">", threshold=10, enabled=False))
        instance = manager.evaluate("a", 20)
        assert instance is None


class TestCreateDefaultAlertManager:
    def test_creates_with_rules(self):
        manager = create_default_alert_manager()
        assert len(manager.get_rules()) > 0
        names = [r.name for r in manager.get_rules()]
        assert "api_high_latency" in names
        assert "llm_daily_budget_warning" in names
        assert "db_slow_queries" in names
