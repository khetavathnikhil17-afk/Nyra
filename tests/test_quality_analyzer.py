"""Tests for the Quality Analyzer."""

from __future__ import annotations

import pytest

from brain.quality_analyzer import QualityAnalyzer
from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def analyzer() -> QualityAnalyzer:
    return QualityAnalyzer()


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="Hello there!",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="happy", intensity=0.6),
        input_analysis=InputAnalysis(
            raw_text="Hello there!",
            intent=Intent.GREET,
            urgency=Urgency.LOW,
            sentiment=Sentiment.POSITIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=False,
            emotional_cues=[],
            entities=["friend"],
        ),
        memories=[],
        tool_outputs={},
        user_profile=UserProfile(user_id="test-user-1"),
        conversation_history=[],
    )


@pytest.fixture
def sample_response() -> BrainResponse:
    return BrainResponse(
        parts=[],
        emotion_tag="joyful",
        confidence=0.8,
        tool_citations=[],
        metadata={"strategy": "direct_response"},
        composition_latency_ms=30.0,
    )


class TestQualityAnalyzer:
    async def test_analyze_returns_scores_dict(
        self, analyzer, sample_context, sample_response
    ) -> None:
        scores = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(scores, dict)
        assert "overall" in scores

    async def test_analyze_includes_all_dimensions(
        self, analyzer, sample_context, sample_response
    ) -> None:
        scores = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert "empathy" in scores
        assert "naturalness" in scores
        assert "helpfulness" in scores
        assert "accuracy" in scores
        assert "memory_usage" in scores
        assert "context_awareness" in scores
        assert "personality_consistency" in scores
        assert "emotional_consistency" in scores
        assert "reasoning_quality" in scores
        assert "tool_usage" in scores

    async def test_analyze_scores_in_valid_range(
        self, analyzer, sample_context, sample_response
    ) -> None:
        scores = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        for key, value in scores.items():
            assert 0.0 <= value <= 1.0, f"{key}={value} out of range"

    async def test_analyze_with_tool_results(
        self, analyzer, sample_context, sample_response
    ) -> None:
        response = BrainResponse(
            parts=[],
            emotion_tag="joyful",
            confidence=0.8,
            tool_citations=["tool1"],
            metadata={},
            composition_latency_ms=30.0,
        )
        scores = await analyzer.analyze(
            context=sample_context,
            response=response,
            tool_results={"tool1": "result"},
        )
        assert scores["tool_usage"] > 0.5

    async def test_analyze_with_reasoning_output(
        self, analyzer, sample_context, sample_response
    ) -> None:
        from brain.interfaces import ReasoningOutput, ReasoningStrategy

        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.DIRECT_RESPONSE,
            confidence=0.8,
            needs_memory=False,
            needs_search=False,
            needs_tools=False,
            tool_names=[],
            reasoning_chain=[],
        )
        scores = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
            reasoning_output=reasoning,
        )
        assert isinstance(scores, dict)

    async def test_analyze_with_memories(
        self, analyzer, sample_context, sample_response
    ) -> None:
        context = Context(
            user_message="I remember you mentioning cats",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="happy", intensity=0.5),
            input_analysis=InputAnalysis(
                raw_text="I remember you mentioning cats",
                intent=Intent.CASUAL_CHAT,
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
            memories=[
                MemoryItem(
                    id="mem-1",
                    content="They like cats",
                    category="preference",
                    importance=0.5,
                    created_at="2026-01-01T00:00:00Z",
                )
            ],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        scores = await analyzer.analyze(
            context=context,
            response=sample_response,
        )
        assert scores["memory_usage"] > 0.5