"""
LLM Cost Tracker — Token usage, cost estimation, budget alerts.

Tracks per-user and per-model token consumption with cost estimation
and configurable budget limits.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from observability.ai_tracing import _detect_provider, _estimate_cost
from observability.interfaces import AlertSeverity, LLMProvider, LLMUsageRecord

logger = logging.getLogger("nyra.observability.llm_cost_tracker")


class LLMCostTracker:
    """Track LLM costs with budget enforcement."""

    def __init__(
        self,
        *,
        daily_budget_usd: float = 100.0,
        monthly_budget_usd: float = 2000.0,
        per_user_daily_limit_usd: float = 10.0,
        alert_threshold_percent: float = 80.0,
    ) -> None:
        self._daily_budget = daily_budget_usd
        self._monthly_budget = monthly_budget_usd
        self._per_user_daily_limit = per_user_daily_limit_usd
        self._alert_threshold = alert_threshold_percent
        self._lock = threading.Lock()
        self._daily_cost = 0.0
        self._monthly_cost = 0.0
        self._user_daily_cost: dict[str, float] = {}
        self._last_daily_reset = self._today()
        self._last_monthly_reset = self._current_month()
        self._alerts: list[dict[str, Any]] = []
        self._budget_exceeded = False
        self._total_requests = 0
        self._total_tokens = 0
        self._by_model: dict[str, dict[str, Any]] = {}

    def record_usage(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        *,
        user_id: str | None = None,
        cached: bool = False,
        request_id: str | None = None,
    ) -> LLMUsageRecord:
        self._maybe_reset()

        cost = _estimate_cost(model, prompt_tokens, completion_tokens)
        provider = _detect_provider(model)

        record = LLMUsageRecord(
            request_id=request_id or "",
            model=model,
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            cost_usd=cost,
            cached=cached,
            user_id=user_id,
        )

        with self._lock:
            self._daily_cost += cost
            self._monthly_cost += cost
            self._total_requests += 1
            self._total_tokens += prompt_tokens + completion_tokens
            if user_id:
                self._user_daily_cost[user_id] = (
                    self._user_daily_cost.get(user_id, 0.0) + cost
                )
            model_stats = self._by_model.setdefault(model, {
                "requests": 0, "tokens": 0, "cost": 0.0,
            })
            model_stats["requests"] += 1
            model_stats["tokens"] += prompt_tokens + completion_tokens
            model_stats["cost"] += cost

            self._check_budgets(user_id)

        return record

    def _check_budgets(self, user_id: str | None = None) -> None:
        daily_pct = (self._daily_cost / self._daily_budget * 100) if self._daily_budget > 0 else 0
        if daily_pct >= self._alert_threshold and not self._budget_exceeded:
            self._budget_exceeded = True
            self._alerts.append({
                "type": "daily_budget_warning",
                "message": f"Daily LLM cost at {daily_pct:.1f}% (${self._daily_cost:.2f}/${self._daily_budget:.2f})",
                "severity": AlertSeverity.WARNING.name,
                "timestamp": time.time(),
            })

        if user_id and self._per_user_daily_limit > 0:
            user_cost = self._user_daily_cost.get(user_id, 0.0)
            if user_cost >= self._per_user_daily_limit:
                self._alerts.append({
                    "type": "user_budget_exceeded",
                    "message": f"User {user_id} daily cost ${user_cost:.2f} exceeds limit ${self._per_user_daily_limit:.2f}",
                    "severity": AlertSeverity.CRITICAL.name,
                    "timestamp": time.time(),
                })

    def _maybe_reset(self) -> None:
        today = self._today()
        if today != self._last_daily_reset:
            self._daily_cost = 0.0
            self._user_daily_cost.clear()
            self._last_daily_reset = today
            self._budget_exceeded = False

        month = self._current_month()
        if month != self._last_monthly_reset:
            self._monthly_cost = 0.0
            self._last_monthly_reset = month

    def _today(self) -> str:
        return time.strftime("%Y-%m-%d")

    def _current_month(self) -> str:
        return time.strftime("%Y-%m")

    def get_cost_summary(self) -> dict[str, Any]:
        return {
            "daily_cost_usd": round(self._daily_cost, 4),
            "monthly_cost_usd": round(self._monthly_cost, 4),
            "daily_budget_usd": self._daily_budget,
            "monthly_budget_usd": self._monthly_budget,
            "daily_budget_used_pct": (
                round(self._daily_cost / self._daily_budget * 100, 1)
                if self._daily_budget > 0 else 0.0
            ),
            "monthly_budget_used_pct": (
                round(self._monthly_cost / self._monthly_budget * 100, 1)
                if self._monthly_budget > 0 else 0.0
            ),
            "budget_exceeded": self._budget_exceeded,
        }

    def get_user_costs(self, limit: int = 50) -> dict[str, float]:
        with self._lock:
            costs = dict(self._user_daily_cost)
        sorted_costs = sorted(costs.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_costs[:limit])

    def get_alerts(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._alerts[-limit:]

    def get_model_costs(self) -> dict[str, float]:
        with self._lock:
            return {model: stats["cost"] for model, stats in self._by_model.items()}

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            by_model = dict(self._by_model)
            total_requests = self._total_requests
            total_tokens = self._total_tokens
        return {
            **self.get_cost_summary(),
            "total_requests": total_requests,
            "total_tokens": total_tokens,
            "by_model": by_model,
        }

    def clear_alerts(self) -> None:
        self._alerts.clear()
