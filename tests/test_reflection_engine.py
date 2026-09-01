"""Tests for the enhanced Reflection Engine."""

from __future__ import annotations

from unittest.mock import Mock

import pytest

from brain.reflection_engine import ReflectionEngine
from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    ReflectionResult,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def reflection_engine() -> ReflectionEngine:
    return ReflectionEngine()


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="I'm feeling really sad today",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="sad", intensity=0.8),
        input_analysis=InputAnalysis(
            raw_text="I'm feeling really sad today",
            intent=Intent.SEEK_COMFORT,
            urgency=Urgency.HIGH,
            sentiment=Sentiment.VERY_NEGATIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=True,
            emotional_cues=["crying", "down"],
            entities=["family"],
        ),
        memories=[
            MemoryItem(
                id="mem-1",
                content="They lost a family member recently",
                category="personal",
                importance=0.8,
                created_at="2026-01-01T00:00:00Z",
            )
        ],
        tool_outputs={},
        user_profile=UserProfile(user_id="test-user-1"),
        conversation_history=[],
    )


@pytest.fixture
def sample_response() -> BrainResponse:
    return BrainResponse(
        parts=[
            Mock(
                modality=Mock(),
                content="I'm here for you. That sounds really hard.",
                metadata={},
            )
        ],
        emotion_tag="compassionate",
        confidence=0.85,
        tool_citations=[],
        metadata={"strategy": "emotional_support", "mood": "sad"},
        composition_latency_ms=50.0,
    )


class TestReflectionEngine:
    async def test_reflect_returns_reflection_result(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result, ReflectionResult)
        assert result.what_happened != ""
        assert result.conversation_summary != ""

    async def test_reflect_includes_success_score(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert 0.0 <= result.success_score <= 1.0

    async def test_reflect_includes_confidence(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert 0.0 <= result.confidence <= 1.0

    async def test_reflect_detects_mistakes(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.mistakes_detected, list)

    async def test_reflect_extracts_knowledge(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.knowledge_gained, list)
        assert len(result.knowledge_gained) > 0

    async def test_reflect_discovers_preferences(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.preferences_discovered, list)

    async def test_reflect_computes_relationship_changes(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.relationship_changes, dict)
        assert "trust" in result.relationship_changes
        assert "attachment" in result.relationship_changes

    async def test_reflect_computes_emotion_changes(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.emotion_changes, dict)

    async def test_reflect_identifies_memory_candidates(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.memory_candidates, list)
        assert len(result.memory_candidates) > 0

    async def test_reflect_generates_follow_ups(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.follow_up_suggestions, list)

    async def test_reflect_identifies_future_reminders(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.future_reminders_extended, list)
        assert len(result.future_reminders_extended) > 0

    async def test_reflect_assesses_hallucination_risk(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert 0.0 <= result.hallucination_risk <= 1.0

    async def test_reflect_generates_improvements(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.improvement_suggestions, list)

    async def test_reflect_computes_quality_scores(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.quality_scores, dict)
        assert "empathy" in result.quality_scores
        assert "helpfulness" in result.quality_scores
        assert "accuracy" in result.quality_scores
        assert "overall" in result.quality_scores

    async def test_reflect_has_learning_recommendations(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.learning_recommendations, list)

    async def test_reflect_detects_recurring_mistakes(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.recurring_mistakes, list)

    async def test_reflect_computes_correction_priority(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert 0.0 <= result.correction_priority <= 1.0

    async def test_reflect_checks_tool_usage(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.tool_usage_correct, bool)

    async def test_reflect_checks_misunderstanding(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.misunderstood_user, bool)

    async def test_reflect_checks_memory_retrieval(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.retrieved_correct_memories, bool)

    async def test_reflect_has_trust_change(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.trust_change, float)

    async def test_reflect_has_attachment_change(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.attachment_change, float)

    async def test_reflect_has_forget_candidates(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result.forget_candidates, list)

    async def test_reflect_has_all_quality_dimensions(
        self, reflection_engine, sample_context, sample_response
    ) -> None:
        result = await reflection_engine.reflect(
            context=sample_context,
            response=sample_response,
        )
        assert result.empathy_score >= 0.0
        assert result.naturalness_score >= 0.0
        assert result.helpfulness_score >= 0.0
        assert result.accuracy_score >= 0.0
        assert result.memory_usage_score >= 0.0
        assert result.context_awareness_score >= 0.0
        assert result.personality_consistency_score >= 0.0
        assert result.emotional_consistency_score >= 0.0
        assert result.reasoning_quality_score >= 0.0
        assert result.tool_usage_score >= 0.0
        assert result.overall_conversation_quality >= 0.0