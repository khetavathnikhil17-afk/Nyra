from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import (
    Confidence,
    LearningExperience,
    ToolPerformance,
)

logger = logging.getLogger("nyra.learning.experience_manager")


class InMemoryExperienceManager:
    """Tracks successful responses and tool performance."""

    def __init__(self) -> None:
        self._experiences: Dict[str, LearningExperience] = {}
        self._user_experiences: Dict[str, List[str]] = {}
        self._tool_performance: Dict[str, ToolPerformance] = {}

    def _tool_key(self, user_id: str, tool_name: str) -> str:
        return f"{user_id}:{tool_name}"

    async def record_experience(
        self, experience: LearningExperience
    ) -> str:
        self._experiences[experience.id] = experience
        user_list = self._user_experiences.setdefault(experience.user_id, [])
        user_list.append(experience.id)
        for tool_name in experience.tools_used:
            key = self._tool_key(experience.user_id, tool_name)
            perf = self._tool_performance.get(key)
            if perf is None:
                perf = ToolPerformance(
                    tool_name=tool_name,
                    user_id=experience.user_id,
                )
                self._tool_performance[key] = perf
            perf.total_count += 1
            if tool_name in experience.tools_succeeded:
                perf.success_count += 1
            elif tool_name in experience.tools_failed:
                perf.failure_count += 1
            perf.last_used = datetime.now(timezone.utc)
            perf.success_rate = (
                perf.success_count / perf.total_count if perf.total_count > 0 else 0.0
            )
        logger.debug(
            "Recorded experience %s for user %s (tools=%s)",
            experience.id,
            experience.user_id,
            experience.tools_used,
        )
        return experience.id

    async def get_successful_patterns(
        self, user_id: str, limit: int = 50
    ) -> List[LearningExperience]:
        exp_ids = self._user_experiences.get(user_id, [])
        results: List[LearningExperience] = []
        for eid in reversed(exp_ids):
            exp = self._experiences.get(eid)
            if exp is None:
                continue
            if exp.user_sentiment in ("positive", "neutral") and len(exp.tools_failed) == 0:
                results.append(exp)
                if len(results) >= limit:
                    break
        return results

    async def get_tool_performance(
        self, user_id: str, tool_name: str
    ) -> Optional[ToolPerformance]:
        key = self._tool_key(user_id, tool_name)
        return self._tool_performance.get(key)

    async def get_all_tool_performance(
        self, user_id: str
    ) -> List[ToolPerformance]:
        results: List[ToolPerformance] = []
        for key, perf in self._tool_performance.items():
            if key.startswith(f"{user_id}:"):
                results.append(perf)
        results.sort(key=lambda p: p.success_rate, reverse=True)
        return results

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        exp_ids = self._user_experiences.get(user_id, [])
        total = len(exp_ids)
        successful = 0
        total_tools = 0
        successful_tools = 0
        for eid in exp_ids:
            exp = self._experiences.get(eid)
            if exp is None:
                continue
            if exp.user_sentiment == "positive":
                successful += 1
            total_tools += len(exp.tools_used)
            successful_tools += len(exp.tools_succeeded)
        return {
            "user_id": user_id,
            "total_experiences": total,
            "successful_experiences": successful,
            "success_rate": successful / total if total > 0 else 0.0,
            "total_tool_uses": total_tools,
            "successful_tool_uses": successful_tools,
            "tool_success_rate": successful_tools / total_tools if total_tools > 0 else 0.0,
        }
