from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import (
    AdaptationResult,
    AdaptationType,
    Confidence,
    LearningSource,
    ToolPerformance,
)

logger = logging.getLogger("nyra.learning.adaptive_learning")


class InMemoryAdaptiveLearner:
    """Adapts tool selection and response style based on learned performance."""

    def __init__(self) -> None:
        self._tool_performance: Dict[str, ToolPerformance] = {}
        self._adaptations: Dict[str, AdaptationResult] = {}
        self._user_adaptations: Dict[str, List[str]] = {}

    def _tool_key(self, user_id: str, tool_name: str) -> str:
        return f"{user_id}:{tool_name}"

    async def record_tool_result(
        self, user_id: str, tool_name: str, success: bool, execution_time_ms: float
    ) -> None:
        key = self._tool_key(user_id, tool_name)
        perf = self._tool_performance.get(key)
        if perf is None:
            perf = ToolPerformance(
                tool_name=tool_name,
                user_id=user_id,
            )
            self._tool_performance[key] = perf
        perf.total_count += 1
        if success:
            perf.success_count += 1
            perf.recent_successes += 1
        else:
            perf.failure_count += 1
            perf.recent_failures += 1
        perf.last_used = datetime.now(timezone.utc)
        perf.success_rate = (
            perf.success_count / perf.total_count if perf.total_count > 0 else 0.0
        )
        total_time = perf.avg_execution_time_ms * (perf.total_count - 1)
        perf.avg_execution_time_ms = (total_time + execution_time_ms) / perf.total_count
        if perf.recent_successes + perf.recent_failures >= 10:
            perf.recent_successes = max(1, perf.recent_successes // 2)
            perf.recent_failures = max(1, perf.recent_failures // 2)
        logger.debug(
            "Recorded tool result: user=%s, tool=%s, success=%s, time=%.1fms",
            user_id, tool_name, success, execution_time_ms,
        )

    async def adapt_tool_selection(
        self, user_id: str, available_tools: List[str], context: Dict[str, Any]
    ) -> List[str]:
        scored: List[tuple[float, str]] = []
        for tool in available_tools:
            key = self._tool_key(user_id, tool)
            perf = self._tool_performance.get(key)
            score = 1.0
            if perf:
                score = perf.success_rate
                if perf.total_count >= 5:
                    score *= 1.1
                if perf.recent_successes > perf.recent_failures:
                    score *= 1.05
                elif perf.recent_failures > perf.recent_successes:
                    score *= 0.95
                if perf.avg_execution_time_ms > 5000:
                    score *= 0.9
            category = context.get("category", "")
            if category and category in tool.lower():
                score *= 1.2
            scored.append((score, tool))
        scored.sort(key=lambda x: x[0], reverse=True)
        ranked = [tool for _, tool in scored]
        logger.debug(
            "Adapted tool selection for user %s: %s", user_id, ranked
        )
        return ranked

    async def adapt_response_style(
        self, user_id: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        adaptations = self._user_adaptations.get(user_id, [])
        style: Dict[str, Any] = {
            "detail_level": "moderate",
            "tone": "friendly",
            "proactiveness": "moderate",
        }
        for aid in adaptations:
            adapt = self._adaptations.get(aid)
            if adapt and adapt.applied:
                if adapt.adaptation_type == AdaptationType.DETAIL_LEVEL:
                    style["detail_level"] = adapt.after_value or "moderate"
                elif adapt.adaptation_type == AdaptationType.TONE_ADJUSTMENT:
                    style["tone"] = adapt.after_value or "friendly"
                elif adapt.adaptation_type == AdaptationType.PROACTIVENESS:
                    style["proactiveness"] = adapt.after_value or "moderate"
        total_interactions = context.get("total_interactions", 0)
        if total_interactions > 50:
            style["proactiveness"] = "high"
        elif total_interactions < 5:
            style["proactiveness"] = "low"
        return style

    async def get_tool_rankings(self, user_id: str) -> List[ToolPerformance]:
        results: List[ToolPerformance] = []
        for key, perf in self._tool_performance.items():
            if key.startswith(f"{user_id}:"):
                results.append(perf)
        results.sort(key=lambda p: p.success_rate, reverse=True)
        return results

    async def get_adaptations(
        self, user_id: str, adaptation_type: Optional[AdaptationType] = None
    ) -> List[AdaptationResult]:
        aids = self._user_adaptations.get(user_id, [])
        results: List[AdaptationResult] = []
        for aid in aids:
            adapt = self._adaptations.get(aid)
            if adapt and adapt.applied:
                if adaptation_type is None or adapt.adaptation_type == adaptation_type:
                    results.append(adapt)
        return results

    async def suggest_adaptation(
        self,
        user_id: str,
        adaptation_type: AdaptationType,
        description: str,
        before_value: Any,
        after_value: Any,
        confidence: Confidence = Confidence.MEDIUM,
    ) -> AdaptationResult:
        result = AdaptationResult(
            user_id=user_id,
            adaptation_type=adaptation_type,
            description=description,
            before_value=before_value,
            after_value=after_value,
            confidence=confidence,
            source=LearningSource.PATTERN_DETECTION,
            applied=True,
        )
        self._adaptations[result.id] = result
        aids = self._user_adaptations.setdefault(user_id, [])
        aids.append(result.id)
        logger.info(
            "Suggested adaptation for user %s: %s (%s -> %s)",
            user_id, adaptation_type.value, before_value, after_value,
        )
        return result

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        tool_count = sum(
            1 for k in self._tool_performance if k.startswith(f"{user_id}:")
        )
        adapt_count = len(self._user_adaptations.get(user_id, []))
        return {
            "user_id": user_id,
            "tools_tracked": tool_count,
            "adaptations_applied": adapt_count,
        }
