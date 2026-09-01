"""Comprehensive tests for Goal Discovery and Goal Prediction engines."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.interfaces import (
    ConversationAnalysis,
    Goal,
    GoalCategory,
    GoalPrediction,
    GoalStatus,
)
from brain.goal_discovery import GoalDiscovery
from brain.goal_prediction import GoalPredictionEngine


@pytest.fixture
def discovery() -> GoalDiscovery:
    return GoalDiscovery()


@pytest.fixture
def predictor() -> GoalPredictionEngine:
    return GoalPredictionEngine()


def _make_analysis(message: str, sentiment: str = "neutral", stress: list = None, intent: str = "casual_chat") -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message=message,
        user_id="user1",
        sentiment=sentiment,
        stress_indicators=stress or [],
        intent=intent,
    )


# ============================================================
# Goal Discovery Tests
# ============================================================


class TestGoalDiscovery:
    """Test goal discovery from conversations."""

    async def test_discover_learning_goal(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to learn Japanese")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) > 0
        assert any("japanese" in s.suggested_title.lower() for s in suggestions)

    async def test_discover_project_goal(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to build a mobile application")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) > 0

    async def test_discover_fitness_goal(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I need to exercise more regularly")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) > 0

    async def test_discover_financial_goal(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to save more money each month")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) > 0

    async def test_discover_creative_goal(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to write a complete book")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) > 0

    async def test_no_suggestion_for_existing_goal(self, discovery: GoalDiscovery) -> None:
        existing = [Goal(goal_id="g1", user_id="user1", title="learn japanese")]
        analysis = _make_analysis("I want to learn japanese.")
        suggestions = await discovery.discover_goals("user1", analysis, existing)
        without_existing = await discovery.discover_goals("user2", _make_analysis("I want to learn japanese."))
        assert len(suggestions) < len(without_existing)

    async def test_empty_message_no_suggestions(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("")
        suggestions = await discovery.discover_goals("user1", analysis)
        assert len(suggestions) == 0

    async def test_create_goal_from_prediction(self, discovery: GoalDiscovery) -> None:
        prediction = GoalPrediction(
            prediction_id="p1",
            user_id="user1",
            suggested_title="Learn Spanish",
            suggested_category=GoalCategory.LEARNING.value,
            confidence=0.8,
        )
        goal = await discovery.create_goal_from_prediction(prediction)
        assert goal.title == "Learn Spanish"
        assert goal.category == GoalCategory.LEARNING.value
        assert goal.confidence_score == 0.8

    async def test_get_suggestions(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to learn coding")
        await discovery.discover_goals("user1", analysis)
        suggestions = await discovery.get_suggestions("user1", min_confidence=0.3)
        assert len(suggestions) > 0

    async def test_clear_suggestions(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to learn guitar")
        await discovery.discover_goals("user1", analysis)
        await discovery.clear_suggestions("user1")
        suggestions = await discovery.get_suggestions("user1")
        assert len(suggestions) == 0


# ============================================================
# Context-Aware Suggestion Timing Tests
# ============================================================


class TestContextAwareTiming:
    """Test context-aware suggestion timing."""

    async def test_no_suggestion_when_stressed(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I'm so stressed about everything", stress=["deadline", "overwhelm"])
        should = await discovery.should_suggest_goal("user1", analysis)
        assert should is False

    async def test_no_suggestion_when_negative(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I feel terrible today", sentiment="very_negative")
        should = await discovery.should_suggest_goal("user1", analysis)
        assert should is False

    async def test_no_suggestion_when_seeking_comfort(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I need comfort", intent="seek_comfort")
        should = await discovery.should_suggest_goal("user1", analysis)
        assert should is False

    async def test_suggestion_when_positive(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I'm feeling great today!", sentiment="positive")
        should = await discovery.should_suggest_goal("user1", analysis)
        assert should is True

    async def test_no_suggestion_with_too_many_goals(self, discovery: GoalDiscovery) -> None:
        existing = [Goal(goal_id=f"g{i}", user_id="user1", title=f"Goal {i}", status="active") for i in range(11)]
        analysis = _make_analysis("I want to learn something new", sentiment="positive")
        should = await discovery.should_suggest_goal("user1", analysis, existing)
        assert should is False

    async def test_get_discovery_summary(self, discovery: GoalDiscovery) -> None:
        analysis = _make_analysis("I want to learn Rust")
        await discovery.discover_goals("user1", analysis)
        summary = await discovery.get_discovery_summary("user1")
        assert "total_predictions" in summary
        assert "categories" in summary


# ============================================================
# Goal Prediction Tests
# ============================================================


class TestGoalPrediction:
    """Test recurring desire detection and goal prediction."""

    async def test_single_mention_no_prediction(self, predictor: GoalPredictionEngine) -> None:
        analysis = _make_analysis("I want to learn Japanese")
        predictions = await predictor.analyze_conversation("user1", analysis)
        assert len(predictions) == 0

    async def test_repeated_mentions_create_prediction(self, predictor: GoalPredictionEngine) -> None:
        analysis1 = _make_analysis("I want to learn Japanese cooking.")
        analysis2 = _make_analysis("I need to learn Japanese cooking.")
        await predictor.analyze_conversation("user1", analysis1)
        predictions = await predictor.analyze_conversation("user1", analysis2)
        assert len(predictions) > 0
        assert predictions[0].confidence >= 0.5

    async def test_confidence_increases_with_repetition(self, predictor: GoalPredictionEngine) -> None:
        for i in range(5):
            analysis = _make_analysis("I want to learn Japanese cooking.")
            await predictor.analyze_conversation("user1", analysis)
        predictions = await predictor.get_predictions("user1", min_confidence=0.3)
        assert len(predictions) > 0
        assert predictions[0].confidence > 0.5

    async def test_get_predictions(self, predictor: GoalPredictionEngine) -> None:
        analysis = _make_analysis("I want to learn Python programming.")
        await predictor.analyze_conversation("user1", analysis)
        analysis2 = _make_analysis("I want to learn Python programming.")
        await predictor.analyze_conversation("user1", analysis2)
        predictions = await predictor.get_predictions("user1")
        assert len(predictions) > 0

    async def test_get_confidence_trend(self, predictor: GoalPredictionEngine) -> None:
        for i in range(3):
            analysis = _make_analysis("I want to learn Rust programming.")
            await predictor.analyze_conversation("user1", analysis)
        trend = await predictor.get_confidence_trend("user1", "learn rust programming")
        assert len(trend) > 0

    async def test_merge_duplicate_desires(self, predictor: GoalPredictionEngine) -> None:
        analysis1 = _make_analysis("I want to learn Python")
        analysis2 = _make_analysis("I want to learn Python programming")
        await predictor.analyze_conversation("user1", analysis1)
        await predictor.analyze_conversation("user1", analysis2)
        merged = await predictor.merge_duplicate_desires("user1")
        assert merged >= 0

    async def test_should_not_suggest_existing_goal(self, predictor: GoalPredictionEngine) -> None:
        analysis = _make_analysis("I want to learn Python")
        existing = ["Learn Python"]
        predictions = await predictor.analyze_conversation("user1", analysis, existing)
        assert len(predictions) == 0


# ============================================================
# Classification Tests
# ============================================================


class TestClassification:
    """Test goal category classification."""

    async def test_classify_learning(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("learn Japanese") == GoalCategory.LEARNING.value

    async def test_classify_fitness(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("exercise more") == GoalCategory.FITNESS.value

    async def test_classify_financial(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("save money") == GoalCategory.FINANCIAL.value

    async def test_classify_career(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("get promotion") == GoalCategory.CAREER.value

    async def test_classify_creative(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("write a book") == GoalCategory.CREATIVE.value

    async def test_classify_relationship(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("improve relationship") == GoalCategory.RELATIONSHIP.value

    async def test_classify_health(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("better sleep") == GoalCategory.HEALTH.value

    async def test_classify_personal(self, predictor: GoalPredictionEngine) -> None:
        assert predictor._classify("something random") == GoalCategory.PERSONAL.value
