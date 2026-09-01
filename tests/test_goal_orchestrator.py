"""Comprehensive tests for the Goal Orchestrator — integration and background tasks."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.goal_analytics import GoalAnalyticsEngine
from brain.goal_discovery import GoalDiscovery
from brain.goal_engine import GoalEngine
from brain.goal_orchestrator import GoalOrchestrator
from brain.goal_prediction import GoalPredictionEngine
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Goal,
    GoalCategory,
    GoalMilestone,
    GoalStatus,
    MotivationState,
    OutputModality,
    ResponsePart,
)
from brain.milestone_engine import MilestoneEngine
from brain.motivation_engine import MotivationEngine
from brain.progress_detector import ProgressDetector
from brain.reminder_intelligence import ReminderIntelligence


@pytest.fixture
def orchestrator() -> GoalOrchestrator:
    return GoalOrchestrator()


@pytest.fixture
def sample_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Learn Python",
        category=GoalCategory.LEARNING.value,
        priority=4,
        status=GoalStatus.ACTIVE.value,
        estimated_duration_days=90,
        progress_percentage=0.2,
        motivation_score=0.6,
        created_at=time.time(),
    )


def _make_analysis(message: str, sentiment: str = "neutral") -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message=message,
        user_id="user1",
        sentiment=sentiment,
    )


# ============================================================
# Goal CRUD Integration Tests
# ============================================================


class TestGoalCRUDIntegration:
    """Test goal CRUD through the orchestrator."""

    async def test_create_goal(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        result = await orchestrator.create_goal(sample_goal)
        assert result.goal_id == sample_goal.goal_id
        assert len(result.milestones) > 0

    async def test_get_goal(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        result = await orchestrator.get_goal(sample_goal.goal_id)
        assert result is not None

    async def test_get_goals(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        goals = await orchestrator.get_goals("user1")
        assert len(goals) == 1

    async def test_get_active_goals(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        active = await orchestrator.get_active_goals("user1")
        assert len(active) == 1

    async def test_update_goal(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        sample_goal.title = "Updated Title"
        result = await orchestrator.update_goal(sample_goal)
        assert result.title == "Updated Title"

    async def test_delete_goal(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        result = await orchestrator.delete_goal(sample_goal.goal_id)
        assert result is True

    async def test_update_progress(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        result = await orchestrator.update_progress(sample_goal.goal_id, 0.5)
        assert result.progress_percentage == 0.5


# ============================================================
# Conversation Processing Tests
# ============================================================


class TestConversationProcessing:
    """Test conversation processing for goal updates."""

    async def test_process_conversation(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        analysis = _make_analysis("I finished chapter 3")
        results = await orchestrator.process_conversation("user1", analysis)
        assert "progress" in results or "motivation" in results

    async def test_process_conversation_discovers_goals(self, orchestrator: GoalOrchestrator) -> None:
        analysis = _make_analysis("I want to learn Japanese")
        results = await orchestrator.process_conversation("user1", analysis)
        assert "discoveries" in results

    async def test_process_conversation_predicts_desires(self, orchestrator: GoalOrchestrator) -> None:
        analysis1 = _make_analysis("I want to learn Rust")
        await orchestrator.process_conversation("user1", analysis1)
        analysis2 = _make_analysis("I want to learn Rust again")
        results = await orchestrator.process_conversation("user1", analysis2)
        assert "predictions" in results


# ============================================================
# Motivation Integration Tests
# ============================================================


class TestMotivationIntegration:
    """Test motivation through the orchestrator."""

    async def test_get_motivation(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        state = await orchestrator.get_motivation(sample_goal.goal_id)
        assert isinstance(state, MotivationState)

    async def test_get_motivation_message(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        message = await orchestrator.get_motivation_message(sample_goal)
        assert isinstance(message, str)
        assert len(message) > 0


# ============================================================
# Analytics Integration Tests
# ============================================================


class TestAnalyticsIntegration:
    """Test analytics through the orchestrator."""

    async def test_get_analytics(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        analytics = await orchestrator.get_analytics("user1")
        assert analytics.total_goals == 1

    async def test_get_category_performance(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        perf = await orchestrator.get_category_performance("user1")
        assert GoalCategory.LEARNING.value in perf

    async def test_predict_completion(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        prediction = await orchestrator.predict_completion(sample_goal)
        assert "likely" in prediction

    async def test_get_abandonment_analysis(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        analysis = await orchestrator.get_abandonment_analysis("user1")
        assert "total_abandoned" in analysis


# ============================================================
# Background Tasks Tests
# ============================================================


class TestBackgroundTasks:
    """Test background task execution."""

    async def test_run_background_tasks(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        results = await orchestrator.run_background_tasks("user1")
        assert "goals_archived" in results
        assert "analytics" in results

    async def test_background_tasks_detects_stalled(self, orchestrator: GoalOrchestrator) -> None:
        old_time = time.time() - (20 * 86400)
        goal = Goal(
            goal_id="stalled1",
            user_id="user1",
            title="Stalled Goal",
            status="active",
            last_interaction=old_time,
            created_at=old_time,
        )
        await orchestrator.create_goal(goal)
        results = await orchestrator.run_background_tasks("user1")
        assert "stalled_goals" in results

    async def test_background_tasks_detects_overdue(self, orchestrator: GoalOrchestrator) -> None:
        past_deadline = str(time.time() - 86400)
        goal = Goal(
            goal_id="overdue1",
            user_id="user1",
            title="Overdue Goal",
            status="active",
            deadline=past_deadline,
        )
        await orchestrator.create_goal(goal)
        results = await orchestrator.run_background_tasks("user1")
        assert "overdue_goals" in results


# ============================================================
# Goal Context Tests
# ============================================================


class TestGoalContext:
    """Test goal context for brain reasoning."""

    async def test_get_goal_context(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        context = await orchestrator.get_goal_context("user1")
        assert "active_goals" in context
        assert "total_goals" in context
        assert context["active_goals"] == 1

    async def test_suggest_goal_from_context(self, orchestrator: GoalOrchestrator) -> None:
        analysis = _make_analysis("I want to learn Spanish", sentiment="positive")
        suggestion = await orchestrator.suggest_goal_from_context("user1", analysis)
        if suggestion:
            assert "suggestion" in suggestion
            assert "confidence" in suggestion


# ============================================================
# Milestone Integration Tests
# ============================================================


class TestMilestoneIntegration:
    """Test milestone operations through the orchestrator."""

    async def test_complete_milestone(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        created = await orchestrator.create_goal(sample_goal)
        if created.milestones:
            milestone_id = created.milestones[0].milestone_id
            result = await orchestrator.complete_milestone(created.goal_id, milestone_id)
            assert result.milestones[0].status == "completed"


# ============================================================
# Persistence Tests
# ============================================================


class TestPersistence:
    """Test persistence operations."""

    async def test_save_and_load(self, orchestrator: GoalOrchestrator, sample_goal: Goal) -> None:
        await orchestrator.create_goal(sample_goal)
        import tempfile
        import os
        filepath = os.path.join(tempfile.gettempdir(), f"test_goals_{uuid.uuid4()}.json")
        try:
            await orchestrator.save_to_file(filepath)
            new_orchestrator = GoalOrchestrator()
            await new_orchestrator.load_from_file(filepath)
            goals = await new_orchestrator.get_goals("user1")
            assert len(goals) == 1
        finally:
            if os.path.exists(filepath):
                os.remove(filepath)
