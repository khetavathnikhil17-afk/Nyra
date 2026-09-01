"""
Goal Analytics — Tracks completion rates, average completion time,
motivation trends, abandonment rate, and achievement history.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any, Dict, List

from brain.exceptions import GoalAnalyticsError
from brain.interfaces import (
    Goal,
    GoalAnalytics,
    GoalStreak,
    GoalStatus,
)

logger = logging.getLogger("nyra.brain.goal_analytics")


class GoalAnalyticsEngine:
    """Computes analytics for user goals."""

    def __init__(self) -> None:
        self._analytics: Dict[str, GoalAnalytics] = {}
        self._completion_history: Dict[str, List[Dict[str, Any]]] = {}
        self._motivation_trends: Dict[str, List[Dict[str, Any]]] = {}
        self._goals_cache: Dict[str, List[Goal]] = {}

    async def analyze(self, user_id: str, goals: List[Goal]) -> GoalAnalytics:
        """Compute comprehensive analytics for a user's goals."""
        try:
            analytics = self._analytics.get(user_id, GoalAnalytics(user_id=user_id))

            total = len(goals)
            completed = sum(1 for g in goals if g.status == GoalStatus.COMPLETED.value)
            abandoned = sum(1 for g in goals if g.status == GoalStatus.ABANDONED.value)
            active = sum(1 for g in goals if g.status in (GoalStatus.ACTIVE.value, GoalStatus.IN_PROGRESS.value))

            analytics.total_goals = total
            analytics.active_goals = active
            analytics.completed_goals = completed
            analytics.abandoned_goals = abandoned

            analytics.completion_rate = completed / total if total > 0 else 0.0
            analytics.abandonment_rate = abandoned / total if total > 0 else 0.0

            # Category breakdown
            category_counts: Dict[str, int] = defaultdict(int)
            for goal in goals:
                category_counts[goal.category] += 1
            analytics.category_breakdown = dict(category_counts)

            # Average completion time
            completed_goals = [g for g in goals if g.status == GoalStatus.COMPLETED.value and g.created_at and g.completed_at]
            if completed_goals:
                durations = []
                for g in completed_goals:
                    duration = g.completed_at - g.created_at
                    durations.append(duration / 86400)
                analytics.average_completion_days = sum(durations) / len(durations)

            # Motivation trends
            analytics.motivation_trends = self._compute_motivation_trends(goals)

            # Achievement history
            analytics.achievement_history = self._compute_achievement_history(goals)

            analytics.last_analyzed = time.time()
            self._analytics[user_id] = analytics
            self._goals_cache[user_id] = goals

            logger.debug(
                "Analytics computed for user %s: %d/%d goals completed",
                user_id,
                completed,
                total,
            )

            return analytics
        except Exception as exc:
            raise GoalAnalyticsError(
                message=f"Analytics computation failed: {exc}",
                module="goal_analytics",
                cause=exc,
            ) from exc

    def _compute_motivation_trends(self, goals: List[Goal]) -> List[Dict[str, Any]]:
        """Compute motivation trend data for recently completed goals."""
        trends: List[Dict[str, Any]] = []
        for goal in goals:
            if goal.status == GoalStatus.COMPLETED.value:
                trends.append({
                    "goal_id": goal.goal_id,
                    "title": goal.title,
                    "motivation_score": goal.motivation_score,
                    "completion_date": goal.completed_at or 0.0,
                    "category": goal.category,
                })
        return trends

    def _compute_achievement_history(self, goals: List[Goal]) -> List[Dict[str, Any]]:
        """Compute achievement history for completed goals."""
        history: List[Dict[str, Any]] = []
        completed_goals = [
            g for g in goals
            if g.status == GoalStatus.COMPLETED.value and g.completed_at
        ]
        for goal in sorted(completed_goals, key=lambda g: g.completed_at or 0, reverse=True):
            history.append({
                "goal_id": goal.goal_id,
                "title": goal.title,
                "category": goal.category,
                "completed_at": goal.completed_at,
                "difficulty": goal.difficulty,
                "estimated_days": goal.estimated_duration_days,
                "actual_days": (goal.completed_at - goal.created_at) / 86400 if goal.created_at and goal.completed_at else 0,
            })
        return history

    async def get_completion_trends(self, user_id: str) -> List[Dict[str, Any]]:
        """Get historical completion trend data per category."""
        return self._completion_history.get(user_id, [])

    async def get_achievement_history(self, user_id: str) -> List[Dict[str, Any]]:
        """Get the achievement history for a user."""
        analytics = self._analytics.get(user_id)
        if analytics:
            return analytics.achievement_history
        return []

    async def get_abandonment_analysis(self, user_id: str, goals: List[Goal]) -> Dict[str, Any]:
        """Analyze abandonment patterns."""
        abandoned = [
            g for g in goals
            if g.status == GoalStatus.ABANDONED.value
        ]
        if not abandoned:
            return {"total_abandoned": 0, "categories": {}, "common_patterns": []}

        categories: Dict[str, int] = defaultdict(int)
        for g in abandoned:
            categories[g.category] += 1

        early_abandonments = sum(
            1 for g in abandoned if (g.progress_percentage or 0) < 0.2
        )
        late_abandonments = sum(
            1 for g in abandoned if g.progress_percentage > 0.8
        )

        return {
            "total_abandoned": len(abandoned),
            "categories": dict(categories),
            "early_abandonments": early_abandonments,
            "late_abandonments": late_abandonments,
            "abandonment_rate": len(abandoned) / len(goals) if goals else 0.0,
        }

    async def predict_completion(self, goal: Goal) -> Dict[str, Any]:
        """Predict whether a goal will complete on time based on current trajectory."""
        if goal.progress_percentage == 0:
            return {"likely": False, "reason": "No progress yet", "predicted_completion": None}

        if goal.deadline:
            try:
                deadline = float(goal.deadline)
            except (ValueError, TypeError):
                deadline = None
        else:
            deadline = None

        now = time.time()
        days_active = (now - goal.created_at) / 86400 if goal.created_at else 1

        if days_active > 0 and goal.progress_percentage > 0:
            rate = goal.progress_percentage / days_active
            remaining = 1.0 - goal.progress_percentage
            predicted_days = remaining / rate if rate > 0 else float("inf")
            predicted_completion = now + (predicted_days * 86400)

            likely = True
            reason = "On track"
            if deadline:
                deadline_time = float(deadline) if isinstance(deadline, (int, float)) else None
                if deadline_time and predicted_completion > deadline_time:
                    likely = False
                    reason = "Behind schedule"

            if goal.motivation_score < 0.3:
                likely = likely and False
                reason = "Low motivation"

            return {
                "likely": likely,
                "reason": reason,
                "predicted_completion": predicted_completion,
                "days_remaining": predicted_days,
            }

        return {"likely": False, "reason": "Insufficient data", "predicted_completion": None}

    async def get_category_performance(self, user_id: str, goals: List[Goal]) -> Dict[str, float]:
        """Get completion rates per goal category."""
        category_results: Dict[str, List[int]] = defaultdict(lambda: [0, 0])  # [total, completed]

        for goal in goals:
            category_results[goal.category][0] += 1
            if goal.status == GoalStatus.COMPLETED.value:
                category_results[goal.category][1] += 1

        return {
            cat: completed / total if total > 0 else 0.0
            for cat, (total, completed) in category_results.items()
        }

    async def get_motivation_trends(self, user_id: str) -> List[Dict[str, Any]]:
        """Get motivation trends for a user."""
        return self._motivation_trends.get(user_id, [])

    async def get_streaks(self, user_id: str) -> List[GoalStreak]:
        """Get activity streaks for a user's goals."""
        streaks: List[GoalStreak] = []
        goals = self._goals_cache.get(user_id, [])
        for goal in goals:
            if goal.last_interaction > 0:
                streak = GoalStreak(
                    goal_id=goal.goal_id,
                    streak_type="interaction",
                    current_streak=1,
                    longest_streak=1,
                    last_activity=goal.last_interaction,
                    streak_start=goal.created_at,
                )
                streaks.append(streak)
        return streaks

    async def get_productivity_score(self, user_id: str) -> float:
        """Calculate an overall productivity score for a user."""
        goals = self._goals_cache.get(user_id, [])
        if not goals:
            return 0.5

        completed = sum(1 for g in goals if g.status == GoalStatus.COMPLETED.value)
        active = sum(1 for g in goals if g.status in ("active", "in_progress"))
        abandoned = sum(1 for g in goals if g.status == GoalStatus.ABANDONED.value)
        total = len(goals)

        completion_score = completed / total if total > 0 else 0.0
        abandonment_penalty = abandoned / total if total > 0 else 0.0
        activity_bonus = min(0.3, active * 0.05)

        avg_progress = sum(g.progress_percentage for g in goals if g.status != GoalStatus.COMPLETED.value) / max(active, 1)

        score = completion_score * 0.4 + (1 - abandonment_penalty) * 0.3 + activity_bonus + avg_progress * 0.3
        return max(0.0, min(1.0, score))

    async def get_comprehensive_analytics(self, user_id: str) -> Dict[str, Any]:
        """Get comprehensive analytics including all metrics."""
        goals = self._goals_cache.get(user_id, [])
        analytics = await self.analyze(user_id, goals)
        streaks = await self.get_streaks(user_id)
        productivity = await self.get_productivity_score(user_id)
        abandonment = await self.get_abandonment_analysis(user_id, goals)
        category_perf = await self.get_category_performance(user_id, goals)

        return {
            "total_goals": analytics.total_goals,
            "active_goals": analytics.active_goals,
            "completed_goals": analytics.completed_goals,
            "abandoned_goals": analytics.abandoned_goals,
            "completion_rate": analytics.completion_rate,
            "abandonment_rate": analytics.abandonment_rate,
            "average_completion_days": analytics.average_completion_days,
            "category_breakdown": analytics.category_breakdown,
            "category_performance": category_perf,
            "streaks": len(streaks),
            "productivity_score": productivity,
            "abandonment_analysis": abandonment,
            "achievement_count": len(analytics.achievement_history),
        }