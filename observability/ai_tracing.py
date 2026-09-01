"""
AI Request Tracing — LLM call tracing, token tracking, latency measurement.

Provides per-request tracing for AI completions with model, token,
and latency metadata.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Optional

from observability.interfaces import (
    LLMProvider,
    LLMUsageRecord,
    SpanContext,
    TraceStatus,
)

logger = logging.getLogger("nyra.observability.ai_tracing")


# Approximate cost per 1K tokens (input/output) by model
MODEL_COSTS: dict[str, dict[str, float]] = {
    "gpt-4": {"input": 0.03, "output": 0.06},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    "claude-3.5-sonnet": {"input": 0.003, "output": 0.015},
    "gemini-pro": {"input": 0.00025, "output": 0.0005},
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
}


class AITracer:
    """Trace individual AI/LLM requests."""

    def __init__(self) -> None:
        self._records: list[LLMUsageRecord] = []
        self._total_tokens = 0
        self._total_cost = 0.0
        self._request_count = 0
        self._error_count = 0
        self._by_model: dict[str, dict[str, Any]] = {}
        self._max_records = 10000

    def start_request(
        self,
        model: str,
        *,
        user_id: str | None = None,
        session_id: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return {
            "request_id": request_id or str(uuid.uuid4()),
            "model": model,
            "user_id": user_id,
            "session_id": session_id,
            "start_time": time.monotonic(),
            "start_wall": time.time(),
        }

    def end_request(
        self,
        context: dict[str, Any],
        *,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        success: bool = True,
        error: str | None = None,
        cached: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> LLMUsageRecord:
        elapsed_ms = (time.monotonic() - context["start_time"]) * 1000
        total_tokens = prompt_tokens + completion_tokens
        provider = _detect_provider(context["model"])
        cost = _estimate_cost(context["model"], prompt_tokens, completion_tokens)

        record = LLMUsageRecord(
            request_id=context["request_id"],
            model=context["model"],
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost,
            latency_ms=elapsed_ms,
            cached=cached,
            timestamp=context["start_wall"],
            user_id=context.get("user_id"),
            session_id=context.get("session_id"),
            status="success" if success else "error",
            error=error,
            metadata=metadata or {},
        )

        self._records.append(record)
        if len(self._records) > self._max_records:
            self._records = self._records[-self._max_records // 2:]

        self._total_tokens += total_tokens
        self._total_cost += cost
        self._request_count += 1
        if not success:
            self._error_count += 1

        model_stats = self._by_model.setdefault(context["model"], {
            "requests": 0, "tokens": 0, "cost": 0.0, "errors": 0,
        })
        model_stats["requests"] += 1
        model_stats["tokens"] += total_tokens
        model_stats["cost"] += cost
        if not success:
            model_stats["errors"] += 1

        logger.debug(
            "LLM request %s: model=%s, tokens=%d, cost=$%.4f, %.0fms",
            context["request_id"][:8],
            context["model"],
            total_tokens,
            cost,
            elapsed_ms,
        )
        return record

    def get_records(self, limit: int = 100) -> list[LLMUsageRecord]:
        return self._records[-limit:]

    def get_records_by_model(self, model: str, limit: int = 100) -> list[LLMUsageRecord]:
        return [r for r in self._records if r.model == model][-limit:]

    def get_records_by_user(self, user_id: str, limit: int = 100) -> list[LLMUsageRecord]:
        return [r for r in self._records if r.user_id == user_id][-limit:]

    def get_stats(self) -> dict[str, Any]:
        return {
            "total_requests": self._request_count,
            "total_tokens": self._total_tokens,
            "total_cost_usd": round(self._total_cost, 4),
            "error_count": self._error_count,
            "avg_tokens_per_request": (
                self._total_tokens // self._request_count
                if self._request_count > 0 else 0
            ),
            "avg_cost_per_request": (
                self._total_cost / self._request_count
                if self._request_count > 0 else 0.0
            ),
            "by_model": dict(self._by_model),
        }

    def get_cost_breakdown(self) -> dict[str, Any]:
        return {
            "total_cost_usd": round(self._total_cost, 4),
            "by_model": {
                model: round(stats["cost"], 4)
                for model, stats in self._by_model.items()
            },
        }


class AITracingMiddleware:
    """Automatic tracing for AI service calls."""

    def __init__(self, tracer: AITracer) -> None:
        self._tracer = tracer

    async def trace_completion(
        self,
        model: str,
        func,
        *,
        user_id: str | None = None,
        session_id: str | None = None,
        **kwargs,
    ) -> dict[str, Any]:
        context = self._tracer.start_request(
            model, user_id=user_id, session_id=session_id,
        )
        try:
            result = await func(**kwargs)
            prompt_tokens = result.get("usage", {}).get("prompt_tokens", 0)
            completion_tokens = result.get("usage", {}).get("completion_tokens", 0)
            self._tracer.end_request(
                context,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                success=True,
            )
            return result
        except Exception as exc:
            self._tracer.end_request(
                context,
                success=False,
                error=str(exc),
            )
            raise


def _detect_provider(model: str) -> LLMProvider:
    model_lower = model.lower()
    if "gpt" in model_lower:
        return LLMProvider.OPENAI
    if "claude" in model_lower:
        return LLMProvider.ANTHROPIC
    if "gemini" in model_lower:
        return LLMProvider.GOOGLE
    return LLMProvider.UNKNOWN


def _estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    costs = MODEL_COSTS.get(model)
    if costs:
        return (prompt_tokens * costs["input"] + completion_tokens * costs["output"]) / 1000
    return 0.0
