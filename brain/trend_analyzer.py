"""
Trend Analyzer — Rolling statistics and historical trend analysis per user.

Tracks quality metrics over time to identify improvement patterns,
detect recurring issues, and generate trend reports.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

from brain.interfaces import PipelineResult, ReflectionResult

logger = logging.getLogger("nyra.brain.trend_analyzer")


class TrendAnalyzer:
    """Analyzes rolling trends per user for quality improvement."""

    def __init__(self, max_history: int = 100) -> None:
        self._max_history = max_history
        self._user_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    async def record(
        self, user_id: str, result: PipelineResult
    ) -> None:
        """Record a pipeline result for trend analysis."""
        entry = self._extract_metrics(user_id, result)
        self._user_history[user_id].append(entry)

        if len(self._user_history[user_id]) > self._max_history:
            self._user_history[user_id] = self._user_history[user_id][
                -self._max_history:
            ]

    async def get_trends(self, user_id: str) -> Dict[str, Any]:
        """Get trend data for a user."""
        history = self._user_history.get(user_id, [])

        if not history:
            return self._empty_trends()

        return {
            "user_id": user_id,
            "total_conversations": len(history),
            "average_empathy": self._average(history, "empathy"),
            "average_accuracy": self._average(history, "accuracy"),
            "average_confidence": self._average(history, "confidence"),
            "average_success_score": self._average(history, "success_score"),
            "average_overall_quality": self._average(history, "overall_quality"),
            "tool_success_rate": self._tool_success_rate(history),
            "hallucination_rate": self._average(history, "hallucination_risk"),
            "memory_recall_quality": self._average(history, "memory_usage"),
            "conversation_satisfaction": self._compute_satisfaction(history),
            "learning_velocity": self._compute_learning_velocity(history),
            "relationship_growth": self._compute_relationship_growth(history),
            "trend_direction": self._compute_trend_direction(history),
            "recent_mistakes": self._recent_mistakes(history),
            "improvement_trajectory": self._compute_improvement_trajectory(history),
        }

    async def get_all_user_trends(self) -> Dict[str, Dict[str, Any]]:
        """Get trends for all users."""
        trends: Dict[str, Dict[str, Any]] = {}
        for user_id in self._user_history:
            trends[user_id] = await self.get_trends(user_id)
        return trends

    async def detect_decline(self, user_id: str, threshold: float = 0.1) -> bool:
        """Detect if a user's quality is declining."""
        history = self._user_history.get(user_id, [])
        if len(history) < 3:
            return False

        recent = history[-5:]
        older = history[-10:-5] if len(history) >= 10 else history[:5]

        recent_avg = self._average(recent, "overall_quality")
        older_avg = self._average(older, "overall_quality")

        return (older_avg - recent_avg) > threshold

    async def detect_improvement(self, user_id: str, threshold: float = 0.1) -> bool:
        """Detect if a user's quality is improving."""
        history = self._user_history.get(user_id, [])
        if len(history) < 3:
            return False

        recent = history[-5:]
        older = history[-10:-5] if len(history) >= 10 else history[:5]

        recent_avg = self._average(recent, "overall_quality")
        older_avg = self._average(older, "overall_quality")

        return (recent_avg - older_avg) > threshold

    def _extract_metrics(
        self, user_id: str, result: PipelineResult
    ) -> Dict[str, Any]:
        """Extract quality metrics from a pipeline result."""
        reflection = result.reflection
        response = result.response

        quality_scores = reflection.quality_scores if reflection else {}

        return {
            "user_id": user_id,
            "empathy": quality_scores.get("empathy", 0.5),
            "accuracy": quality_scores.get("accuracy", 0.5),
            "confidence": response.confidence,
            "success_score": reflection.success_score if reflection else 0.5,
            "overall_quality": quality_scores.get("overall", 0.5),
            "hallucination_risk": reflection.hallucination_risk if reflection else 0.0,
            "memory_usage": quality_scores.get("memory_usage", 0.5),
            "tool_usage": quality_scores.get("tool_usage", 0.5),
            "has_tool_citations": len(response.tool_citations) > 0,
            "has_memories": len(result.context.memories) > 0,
            "mistakes_count": len(reflection.mistakes_detected) if reflection else 0,
            "improvement_suggestions_count": (
                len(reflection.improvement_suggestions) if reflection else 0
            ),
            "relationship_impact": (
                reflection.relationship_impact if reflection else 0.0
            ),
            "importance_score": reflection.importance_score if reflection else 0.2,
            "total_latency_ms": result.total_latency_ms,
        }

    def _average(
        self, history: List[Dict[str, Any]], key: str
    ) -> float:
        """Compute average of a key across history."""
        if not history:
            return 0.0
        values = [entry.get(key, 0.0) for entry in history]
        return round(sum(values) / len(values), 2)

    def _tool_success_rate(self, history: List[Dict[str, Any]]) -> float:
        """Compute tool success rate."""
        if not history:
            return 0.0
        with_tools = [e for e in history if e.get("has_tool_citations")]
        if not with_tools:
            return 0.0
        successful = [
            e for e in with_tools if e.get("mistakes_count", 0) == 0
        ]
        return round(len(successful) / len(with_tools), 2)

    def _compute_satisfaction(
        self, history: List[Dict[str, Any]]
    ) -> float:
        """Compute estimated conversation satisfaction."""
        if not history:
            return 0.0
        weights = [
            min(1.0, 0.3 + i * 0.1) for i in range(len(history))
        ]
        total = sum(
            w * e.get("overall_quality", 0.5)
            for w, e in zip(weights, history)
        )
        return round(total / sum(weights), 2)

    def _compute_learning_velocity(
        self, history: List[Dict[str, Any]]
    ) -> float:
        """Compute learning velocity (rate of improvement)."""
        if len(history) < 2:
            return 0.0
        recent = history[-10:]
        if len(recent) < 2:
            return 0.0
        first = recent[0].get("overall_quality", 0.5)
        last = recent[-1].get("overall_quality", 0.5)
        return round((last - first) / len(recent), 4)

    def _compute_relationship_growth(
        self, history: List[Dict[str, Any]]
    ) -> float:
        """Compute relationship growth trend."""
        if len(history) < 2:
            return 0.0
        recent = history[-10:]
        impacts = [e.get("relationship_impact", 0.0) for e in recent]
        return round(sum(impacts) / len(impacts), 2)

    def _compute_trend_direction(
        self, history: List[Dict[str, Any]]
    ) -> str:
        """Compute overall trend direction."""
        if len(history) < 3:
            return "insufficient_data"
        recent = history[-5:]
        older = history[-10:-5] if len(history) >= 10 else history[:5]
        recent_avg = self._average(recent, "overall_quality")
        older_avg = self._average(older, "overall_quality")
        diff = recent_avg - older_avg
        if diff > 0.05:
            return "improving"
        if diff < -0.05:
            return "declining"
        return "stable"

    def _recent_mistakes(
        self, history: List[Dict[str, Any]]
    ) -> List[str]:
        """Get recent mistakes from history."""
        recent = history[-5:]
        mistakes: List[str] = []
        for entry in recent:
            if entry.get("mistakes_count", 0) > 0:
                mistakes.append(f"High mistake count in recent conversation")
        return mistakes[:3]

    def _compute_improvement_trajectory(
        self, history: List[Dict[str, Any]]
    ) -> List[float]:
        """Compute improvement trajectory over time."""
        return [
            round(e.get("overall_quality", 0.5), 2) for e in history[-20:]
        ]

    def _empty_trends(self) -> Dict[str, Any]:
        """Return empty trend data."""
        return {
            "user_id": "",
            "total_conversations": 0,
            "average_empathy": 0.0,
            "average_accuracy": 0.0,
            "average_confidence": 0.0,
            "average_success_score": 0.0,
            "average_overall_quality": 0.0,
            "tool_success_rate": 0.0,
            "hallucination_rate": 0.0,
            "memory_recall_quality": 0.0,
            "conversation_satisfaction": 0.0,
            "learning_velocity": 0.0,
            "relationship_growth": 0.0,
            "trend_direction": "no_data",
            "recent_mistakes": [],
            "improvement_trajectory": [],
        }