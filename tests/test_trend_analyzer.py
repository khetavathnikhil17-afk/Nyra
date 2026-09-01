"""Tests for the Trend Analyzer."""

from __future__ import annotations

import pytest

from brain.trend_analyzer import TrendAnalyzer
from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    PipelineResult,
    ReflectionResult,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def trend_analyzer() -> TrendAnalyzer:
    return TrendAnalyzer(max_history=10)


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="Hello!",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="happy", intensity=0.5),
        input_analysis=InputAnalysis(
            raw_text="Hello!",
            intent=Intent.GREET,
            urgency=Urgency.LOW,
            sentiment=Sentiment.POSITIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=False,
            emotional_cues=[],
            entities=[],
        ),
        memories=[],
        tool_outputs={},
        user_profile=UserProfile(user_id="test-user-1"),
        conversation_history=[],
    )


@pytest.fixture
def sample_reflection() -> ReflectionResult:
    return ReflectionResult(
        what_happened="User greeted with positive sentiment",
        what_was_learned=["User is friendly"],
        should_store_memory=False,
        memory_content=None,
        importance_score=0.3,
        relationship_impact=0.1,
        future_reminders=[],
        topics_to_revisit=[],
        reflection_latency_ms=10.0,
        conversation_summary="User said hello",
        success_score=0.8,
        confidence=0.9,
        mistakes_detected=[],
        knowledge_gained=["User is friendly"],
        preferences_discovered=[],
        relationship_changes={"trust": 0.1, "attachment": 0.05, "overall": 0.075},
        emotion_changes={"mood": 0.5, "mood_label": 1.0},
        memory_candidates=[],
        follow_up_suggestions=[],
        future_reminders_extended=[],
        hallucination_risk=0.1,
        improvement_suggestions=[],
        quality_scores={
            "empathy": 0.7,
            "naturalness": 0.8,
            "helpfulness": 0.6,
            "accuracy": 0.7,
            "memory_usage": 0.5,
            "context_awareness": 0.6,
            "personality_consistency": 0.8,
            "emotional_consistency": 0.7,
            "reasoning_quality": 0.7,
            "tool_usage": 0.5,
            "overall": 0.66,
        },
        learning_recommendations=[],
        correction_priority=0.0,
        recurring_mistakes=[],
        tool_usage_correct=True,
        could_have_answered_better=False,
        misunderstood_user=False,
        retrieved_correct_memories=True,
        trust_change=0.1,
        attachment_change=0.05,
        new_preference=False,
        should_forget=False,
        forget_candidates=[],
    )


@pytest.fixture
def sample_result(sample_context, sample_reflection) -> PipelineResult:
    return PipelineResult(
        response=BrainResponse(
            parts=[],
            emotion_tag="joyful",
            confidence=0.8,
            tool_citations=[],
            metadata={},
            composition_latency_ms=30.0,
        ),
        reflection=sample_reflection,
        input_analysis=sample_context.input_analysis,
        reasoning=None,
        plan=None,
        context=sample_context,
        total_latency_ms=50.0,
    )


class TestTrendAnalyzer:
    async def test_record_stores_entry(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert trends["total_conversations"] == 1

    async def test_get_trends_returns_dict(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert isinstance(trends, dict)
        assert "average_empathy" in trends
        assert "average_accuracy" in trends
        assert "average_confidence" in trends

    async def test_get_trends_empty_for_new_user(
        self, trend_analyzer
    ) -> None:
        trends = await trend_analyzer.get_trends("new-user")
        assert trends["total_conversations"] == 0
        assert trends["trend_direction"] == "no_data"

    async def test_get_all_user_trends(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        await trend_analyzer.record("user-2", sample_result)
        all_trends = await trend_analyzer.get_all_user_trends()
        assert "user-1" in all_trends
        assert "user-2" in all_trends

    async def test_detect_decline_false_for_single_entry(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        decline = await trend_analyzer.detect_decline("user-1")
        assert decline is False

    async def test_detect_improvement_false_for_single_entry(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        improvement = await trend_analyzer.detect_improvement("user-1")
        assert improvement is False

    async def test_trend_history_limited(
        self, trend_analyzer, sample_result
    ) -> None:
        for _ in range(15):
            await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert trends["total_conversations"] == 10

    async def test_trends_include_learning_velocity(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert "learning_velocity" in trends

    async def test_trends_include_relationship_growth(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert "relationship_growth" in trends

    async def test_trends_include_improvement_trajectory(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert "improvement_trajectory" in trends
        assert isinstance(trends["improvement_trajectory"], list)

    async def test_trends_include_conversation_satisfaction(
        self, trend_analyzer, sample_result
    ) -> None:
        await trend_analyzer.record("user-1", sample_result)
        trends = await trend_analyzer.get_trends("user-1")
        assert "conversation_satisfaction" in trends