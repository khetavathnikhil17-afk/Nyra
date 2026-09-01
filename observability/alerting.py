"""
Alerting — Alert rules, evaluation, and notification.

Provides a configurable alerting system with rules,
state tracking, and notification dispatch.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Coroutine, Optional

from observability.interfaces import (
    AlertInstance,
    AlertRule,
    AlertSeverity,
    AlertState,
)

logger = logging.getLogger("nyra.observability.alerting")


class AlertManager:
    """Manage alert rules, evaluate conditions, and dispatch notifications."""

    def __init__(self) -> None:
        self._rules: dict[str, AlertRule] = {}
        self._instances: dict[str, AlertInstance] = {}
        self._history: list[dict[str, Any]] = []
        self._max_history = 1000
        self._notifiers: list[Callable[..., Coroutine[Any, Any, None]]] = []
        self._silences: dict[str, float] = {}

    def add_rule(self, rule: AlertRule) -> None:
        self._rules[rule.name] = rule
        logger.info("Alert rule added: %s (severity=%s)", rule.name, rule.severity.name)

    def remove_rule(self, name: str) -> bool:
        return self._rules.pop(name, None) is not None

    def get_rule(self, name: str) -> AlertRule | None:
        return self._rules.get(name)

    def get_rules(self) -> list[AlertRule]:
        return list(self._rules.values())

    def add_notifier(
        self,
        notifier: Callable[..., Coroutine[Any, Any, None]],
    ) -> None:
        self._notifiers.append(notifier)

    def evaluate(
        self,
        rule_name: str,
        current_value: float,
    ) -> AlertInstance | None:
        rule = self._rules.get(rule_name)
        if not rule or not rule.enabled:
            return None

        if rule_name in self._silences:
            if time.time() < self._silences[rule_name]:
                return None
            else:
                del self._silences[rule_name]

        if rule.evaluate(current_value):
            instance = self._instances.get(rule_name)
            if instance is None or instance.state == AlertState.RESOLVED:
                instance = AlertInstance(
                    rule_name=rule_name,
                    state=AlertState.FIRING,
                    severity=rule.severity,
                    current_value=current_value,
                    threshold=rule.threshold,
                    message=f"{rule_name}: value {current_value} {rule.condition} threshold {rule.threshold}",
                    labels=rule.labels,
                )
                self._instances[rule_name] = instance
                self._record_event("firing", instance)
                logger.warning("Alert FIRING: %s", instance.message)
                return instance
            else:
                instance.current_value = current_value
                return instance
        else:
            instance = self._instances.get(rule_name)
            if instance and instance.state == AlertState.FIRING:
                instance.state = AlertState.RESOLVED
                instance.resolved_at = time.time()
                self._record_event("resolved", instance)
                logger.info("Alert RESOLVED: %s", rule_name)
                return instance
        return None

    def evaluate_all(
        self,
        metrics: dict[str, float],
    ) -> list[AlertInstance]:
        results = []
        for name, rule in self._rules.items():
            if name in metrics:
                instance = self.evaluate(name, metrics[name])
                if instance:
                    results.append(instance)
        return results

    def silence(self, rule_name: str, duration_seconds: float) -> None:
        self._silences[rule_name] = time.time() + duration_seconds
        logger.info("Alert silenced: %s for %ds", rule_name, duration_seconds)

    def get_active_alerts(self) -> list[AlertInstance]:
        return [
            i for i in self._instances.values()
            if i.state == AlertState.FIRING
        ]

    def get_all_instances(self) -> list[AlertInstance]:
        return list(self._instances.values())

    def get_history(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._history[-limit:]

    def _record_event(self, event_type: str, instance: AlertInstance) -> None:
        self._history.append({
            "event": event_type,
            "rule": instance.rule_name,
            "severity": instance.severity.name,
            "message": instance.message,
            "timestamp": time.time(),
        })
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history // 2:]

    def get_stats(self) -> dict[str, Any]:
        active = self.get_active_alerts()
        return {
            "total_rules": len(self._rules),
            "active_alerts": len(active),
            "total_instances": len(self._instances),
            "silenced_rules": len(self._silences),
            "active_by_severity": {
                s.name: sum(1 for a in active if a.severity == s)
                for s in AlertSeverity
            },
            "history_count": len(self._history),
        }


# ───── Default Alert Rules ─────

DEFAULT_API_RULES = [
    AlertRule(
        name="api_high_latency",
        condition=">",
        threshold=200.0,
        severity=AlertSeverity.WARNING,
        duration_seconds=60.0,
        annotations={"summary": "API latency exceeds 200ms"},
    ),
    AlertRule(
        name="api_high_error_rate",
        condition=">",
        threshold=0.05,
        severity=AlertSeverity.CRITICAL,
        duration_seconds=30.0,
        annotations={"summary": "API error rate exceeds 5%"},
    ),
    AlertRule(
        name="api_low_throughput",
        condition="<",
        threshold=10.0,
        severity=AlertSeverity.WARNING,
        duration_seconds=120.0,
        annotations={"summary": "API throughput below 10 req/s"},
    ),
]

DEFAULT_LLM_RULES = [
    AlertRule(
        name="llm_daily_budget_warning",
        condition=">",
        threshold=80.0,
        severity=AlertSeverity.WARNING,
        annotations={"summary": "LLM daily budget usage exceeds 80%"},
    ),
    AlertRule(
        name="llm_high_error_rate",
        condition=">",
        threshold=0.10,
        severity=AlertSeverity.CRITICAL,
        duration_seconds=60.0,
        annotations={"summary": "LLM error rate exceeds 10%"},
    ),
    AlertRule(
        name="llm_high_latency",
        condition=">",
        threshold=5000.0,
        severity=AlertSeverity.WARNING,
        duration_seconds=120.0,
        annotations={"summary": "LLM average latency exceeds 5s"},
    ),
]

DEFAULT_DB_RULES = [
    AlertRule(
        name="db_slow_queries",
        condition=">",
        threshold=0.10,
        severity=AlertSeverity.WARNING,
        duration_seconds=60.0,
        annotations={"summary": "Slow query rate exceeds 10%"},
    ),
    AlertRule(
        name="db_high_error_rate",
        condition=">",
        threshold=0.01,
        severity=AlertSeverity.CRITICAL,
        duration_seconds=30.0,
        annotations={"summary": "Database error rate exceeds 1%"},
    ),
]


def create_default_alert_manager() -> AlertManager:
    """Create an AlertManager with sensible default rules."""
    manager = AlertManager()
    for rule in DEFAULT_API_RULES + DEFAULT_LLM_RULES + DEFAULT_DB_RULES:
        manager.add_rule(rule)
    return manager
