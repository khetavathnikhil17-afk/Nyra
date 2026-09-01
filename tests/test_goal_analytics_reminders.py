"""Comprehensive tests for Goal Analytics and Reminder Intelligence."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.goal_analytics import GoalAnalyticsEngine
from brain.interfaces import (
    ConversationAnalysis,
    Goal,
    GoalAnalytics,
    GoalCategory,
    GoalMilestone,
    GoalReminder,
    GoalStatus,
    MilestoneStatus,
    ReminderReason,
)
from brain.reminder_intelligence import ReminderIntelligence


# ============================================================
# Goal Analytics Tests
# ============================================================


@pytest.fixture
def analytics_engine() -> GoalAnalyticsEngine:
    return GoalAnalyticsEngine()


@pytest.fixture
def reminder_engine() -> ReminderIntelligence:
    return ReminderIntelligence()


@pytest.fixture
def sample_goals() -> list:
    now = time.time()
    return [
        Goal(goal_id="g1", user_id="user1", title="Learn Python", category="learning", status="active", progress_percentage=0.5, created_at=now - 86400 * 30, last_interaction=now),
        Goal(goal_id="g2", user_id="user1", title="Get Fit", category="fitness", status="completed", progress_percentage=1.0, created_at=now - 86400 * 60, completed_at=now - 86400 * 10, last_interaction=now),
        Goal(goal_id="g3", user_id="user1", title="Save Money", category="financial", status="abandoned", progress_percentage=0.1, created_at=now - 86400 * 20, last_interaction=now - 86400 * 25),
    ]


def _make_analysis(message: str, sentiment: str = "neutral") -> ConversationAnalysis:
    return ConversationAnalysis(user_message=message, user_id="user1", sentiment=sentiment)


class TestGoalAnalytics:
    """Test analytics computation."""

    async def test_analyze(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert analytics.total_goals == 3
        assert analytics.active_goals == 1
        assert analytics.completed_goals == 1
        assert analytics.abandoned_goals == 1

    async def test_completion_rate(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert abs(analytics.completion_rate - 1 / 3) < 0.01

    async def test_abandonment_rate(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert abs(analytics.abandonment_rate - 1 / 3) < 0.01

    async def test_category_breakdown(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert "learning" in analytics.category_breakdown
        assert "fitness" in analytics.category_breakdown

    async def test_average_completion_days(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert analytics.average_completion_days > 0

    async def test_achievement_history(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analytics = await analytics_engine.analyze("user1", sample_goals)
        assert len(analytics.achievement_history) == 1

    async def test_empty_goals(self, analytics_engine: GoalAnalyticsEngine) -> None:
        analytics = await analytics_engine.analyze("user1", [])
        assert analytics.total_goals == 0
        assert analytics.completion_rate == 0.0

    async def test_get_category_performance(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        perf = await analytics_engine.get_category_performance("user1", sample_goals)
        assert "learning" in perf
        assert "fitness" in perf

    async def test_get_abandonment_analysis(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        analysis = await analytics_engine.get_abandonment_analysis("user1", sample_goals)
        assert "total_abandoned" in analysis
        assert analysis["total_abandoned"] == 1

    async def test_predict_completion_no_progress(self, analytics_engine: GoalAnalyticsEngine) -> None:
        goal = Goal(goal_id="p1", user_id="user1", title="No Progress", progress_percentage=0.0)
        prediction = await analytics_engine.predict_completion(goal)
        assert prediction["likely"] is False

    async def test_predict_completion_on_track(self, analytics_engine: GoalAnalyticsEngine) -> None:
        goal = Goal(
            goal_id="p2", user_id="user1", title="On Track",
            progress_percentage=0.5, created_at=time.time() - 86400 * 10,
            deadline=str(time.time() + 86400 * 20), motivation_score=0.7,
        )
        prediction = await analytics_engine.predict_completion(goal)
        assert "likely" in prediction

    async def test_get_streaks(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        await analytics_engine.analyze("user1", sample_goals)
        streaks = await analytics_engine.get_streaks("user1")
        assert isinstance(streaks, list)

    async def test_get_productivity_score(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        await analytics_engine.analyze("user1", sample_goals)
        score = await analytics_engine.get_productivity_score("user1")
        assert 0.0 <= score <= 1.0

    async def test_get_comprehensive_analytics(self, analytics_engine: GoalAnalyticsEngine, sample_goals: list) -> None:
        await analytics_engine.analyze("user1", sample_goals)
        comprehensive = await analytics_engine.get_comprehensive_analytics("user1")
        assert "total_goals" in comprehensive
        assert "productivity_score" in comprehensive
        assert "category_performance" in comprehensive


# ============================================================
# Reminder Intelligence Tests
# ============================================================


class TestReminderIntelligence:
    """Test contextual reminder generation."""

    async def test_generate_reminders(self, reminder_engine: ReminderIntelligence) -> None:
        now = time.time()
        goal = Goal(
            goal_id="r1", user_id="user1", title="Test Goal", status="active",
            last_interaction=now - 86400 * 20, progress_percentage=0.1, motivation_score=0.2,
        )
        analysis = _make_analysis("Hello")
        reminders = await reminder_engine.generate_reminders("user1", [goal], analysis)
        assert isinstance(reminders, list)

    async def test_no_reminders_for_completed_goals(self, reminder_engine: ReminderIntelligence) -> None:
        goal = Goal(goal_id="r2", user_id="user1", title="Done", status="completed")
        analysis = _make_analysis("Hello")
        reminders = await reminder_engine.generate_reminders("user1", [goal], analysis)
        assert len(reminders) == 0

    async def test_celebration_reminder(self, reminder_engine: ReminderIntelligence) -> None:
        goal = Goal(
            goal_id="r3", user_id="user1", title="Completed Goal",
            status="completed", completed_at=time.time(),
        )
        celebration = await reminder_engine.generate_celebration("user1", goal)
        assert celebration is not None
        assert celebration.reason == ReminderReason.CELEBRATION.value

    async def test_no_celebration_for_incomplete(self, reminder_engine: ReminderIntelligence) -> None:
        goal = Goal(goal_id="r4", user_id="user1", title="Active Goal", status="active")
        celebration = await reminder_engine.generate_celebration("user1", goal)
        assert celebration is None

    async def test_get_pending_reminders(self, reminder_engine: ReminderIntelligence) -> None:
        pending = await reminder_engine.get_pending_reminders("user1")
        assert isinstance(pending, list)

    async def test_clear_history(self, reminder_engine: ReminderIntelligence) -> None:
        cleared = await reminder_engine.clear_history("user1", days=0)
        assert cleared >= 0

    async def test_reminder_priority_calculation(self, reminder_engine: ReminderIntelligence) -> None:
        goal = Goal(goal_id="r5", user_id="user1", title="High Priority", priority=5, emotional_importance=0.9, progress_percentage=0.1)
        priority = reminder_engine._calculate_priority(goal, "milestone_due")
        assert 0.0 <= priority <= 1.0

    async def test_too_many_recent_reminders(self, reminder_engine: ReminderIntelligence) -> None:
        now = time.time()
        old_time = now - (86400 * 20)
        goal = Goal(goal_id="r6", user_id="user1", title="Spammed Goal", status="in_progress", last_interaction=old_time, created_at=now - 86400 * 60, progress_percentage=0.1, motivation_score=0.2)
        analysis = _make_analysis("Hello there friend how are you today")
        for _ in range(3):
            await reminder_engine.generate_reminders("user1", [goal], analysis)
        assert reminder_engine._too_many_recent("user1", "r6")
