"""Comprehensive tests for the Motivation Engine — tracking, updates, burnout, and celebrations."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Goal,
    GoalCategory,
    GoalStatus,
    MotivationState,
    OutputModality,
    ResponsePart,
    Sentiment,
)
from brain.motivation_engine import MotivationEngine


@pytest.fixture
def engine() -> MotivationEngine:
    return MotivationEngine()


@pytest.fixture
def sample_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Learn Python",
        category=GoalCategory.LEARNING.value,
        status=GoalStatus.ACTIVE.value,
        progress_percentage=0.3,
        motivation_score=0.6,
    )


def _make_analysis(message: str, sentiment: str = "neutral", stress: list = None) -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message=message,
        user_id="user1",
        sentiment=sentiment,
        stress_indicators=stress or [],
    )


# ============================================================
# State Management Tests
# ============================================================


class TestStateManagement:
    """Test motivation state creation and retrieval."""

    async def test_get_or_create_state(self, engine: MotivationEngine) -> None:
        state = await engine.get_or_create_state("goal1")
        assert state.goal_id == "goal1"
        assert state.motivation == 0.5

    async def test_get_motivation(self, engine: MotivationEngine) -> None:
        state = await engine.get_motivation("goal1")
        assert state.goal_id == "goal1"

    async def test_get_all_motivation(self, engine: MotivationEngine) -> None:
        await engine.get_or_create_state("g1")
        await engine.get_or_create_state("g2")
        all_states = await engine.get_all_motivation("user1")
        assert len(all_states) == 2


# ============================================================
# Motivation Update Tests
# ============================================================


class TestMotivationUpdates:
    """Test motivation state updates based on conversation context."""

    async def test_positive_sentiment_boosts_motivation(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        old_motivation = state.motivation
        analysis = _make_analysis("I'm doing great!", sentiment="very_positive")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.motivation > old_motivation

    async def test_negative_sentiment_reduces_motivation(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        old_motivation = state.motivation
        analysis = _make_analysis("This is terrible", sentiment="very_negative")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.motivation < old_motivation

    async def test_stress_increases_burnout(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        analysis = _make_analysis("I'm so stressed", stress=["deadline", "pressure"])
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.burnout_risk > 0.0

    async def test_completed_goal_boosts_motivation(self, engine: MotivationEngine) -> None:
        goal = Goal(goal_id="c1", user_id="user1", title="Done", status=GoalStatus.COMPLETED.value, progress_percentage=1.0)
        state = await engine.get_or_create_state(goal.goal_id)
        old_motivation = state.motivation
        analysis = _make_analysis("I did it!", sentiment="very_positive")
        await engine.update_motivation(goal.goal_id, analysis, goal=goal)
        assert state.motivation > old_motivation

    async def test_high_progress_boosts_momentum(self, engine: MotivationEngine) -> None:
        goal = Goal(goal_id="h1", user_id="user1", title="High Progress", status="active", progress_percentage=0.7)
        state = await engine.get_or_create_state(goal.goal_id)
        analysis = _make_analysis("Making great progress")
        await engine.update_motivation(goal.goal_id, analysis, goal=goal)
        assert state.momentum > 0.0

    async def test_struggling_increases_frustration(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        analysis = _make_analysis("I'm struggling with this")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.frustration > 0.0

    async def test_doing_great_boosts_motivation(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        old_motivation = state.motivation
        analysis = _make_analysis("I'm doing great with this!")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.motivation > old_motivation


# ============================================================
# Burnout and Recovery Tests
# ============================================================


class TestBurnoutRecovery:
    """Test burnout risk and recovery mechanics."""

    async def test_get_burnout_risk(self, engine: MotivationEngine) -> None:
        state = await engine.get_or_create_state("goal1")
        state.burnout_risk = 0.8
        risk = await engine.get_burnout_risk("goal1")
        assert risk == 0.8

    async def test_burnout_recovery(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = await engine.get_or_create_state(sample_goal.goal_id)
        state.burnout_risk = 0.8
        state.frustration = 0.2
        analysis = _make_analysis("Feeling better now", sentiment="positive")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        assert state.burnout_risk < 0.8


# ============================================================
# Encouragement Message Tests
# ============================================================


class TestEncouragementMessages:
    """Test dynamic encouragement message generation."""

    async def test_burnout_message(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = MotivationState(goal_id=sample_goal.goal_id, burnout_risk=0.8)
        message = await engine.get_encouragement_message(sample_goal, state)
        assert "breather" in message.lower() or "rest" in message.lower()

    async def test_frustration_message(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = MotivationState(goal_id=sample_goal.goal_id, frustration=0.7)
        message = await engine.get_encouragement_message(sample_goal, state)
        assert "step" in message.lower() or "frustrating" in message.lower()

    async def test_low_motivation_message(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = MotivationState(goal_id=sample_goal.goal_id, motivation=0.2)
        message = await engine.get_encouragement_message(sample_goal, state)
        assert "got this" in message.lower() or "small steps" in message.lower()

    async def test_high_progress_message(self, engine: MotivationEngine) -> None:
        goal = Goal(goal_id="hp1", user_id="user1", title="Almost There", progress_percentage=0.8)
        state = MotivationState(goal_id=goal.goal_id, motivation=0.5)
        message = await engine.get_encouragement_message(goal, state)
        assert "great" in message.lower() or "finish" in message.lower() or "keep" in message.lower()

    async def test_high_motivation_message(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        state = MotivationState(goal_id=sample_goal.goal_id, motivation=0.8, momentum=0.5)
        message = await engine.get_encouragement_message(sample_goal, state)
        assert "energy" in message.lower() or "contagious" in message.lower()


# ============================================================
# Celebration and Summary Tests
# ============================================================


class TestCelebrationsAndSummary:
    """Test celebration opportunities and motivation summary."""

    async def test_add_celebration(self, engine: MotivationEngine) -> None:
        await engine.add_celebration("goal1", "Completed first milestone!")
        opportunities = await engine.get_celebration_opportunities("user1")
        assert "Completed first milestone!" in opportunities

    async def test_get_motivation_summary(self, engine: MotivationEngine) -> None:
        await engine.get_or_create_state("g1")
        await engine.get_or_create_state("g2")
        summary = await engine.get_motivation_summary("user1")
        assert "average_motivation" in summary
        assert "average_confidence" in summary

    async def test_get_motivation_trends(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        analysis = _make_analysis("Working on it")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        trends = await engine.get_motivation_trends(sample_goal.goal_id)
        assert len(trends) > 0


# ============================================================
# History Tracking Tests
# ============================================================


class TestHistoryTracking:
    """Test motivation history recording."""

    async def test_state_change_recorded(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        analysis = _make_analysis("I'm feeling good", sentiment="positive")
        await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        trends = await engine.get_motivation_trends(sample_goal.goal_id)
        assert len(trends) == 1
        assert "old" in trends[0]
        assert "new" in trends[0]

    async def test_history_capped_at_100(self, engine: MotivationEngine, sample_goal: Goal) -> None:
        for i in range(110):
            analysis = _make_analysis(f"Message {i}")
            await engine.update_motivation(sample_goal.goal_id, analysis, goal=sample_goal)
        trends = await engine.get_motivation_trends(sample_goal.goal_id)
        assert len(trends) <= 100
