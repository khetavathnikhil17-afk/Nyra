"""Tests for the Conversation Analyzer."""

from __future__ import annotations

import pytest

from brain.conversation_analyzer import ConversationAnalyzer
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Context,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def analyzer() -> ConversationAnalyzer:
    return ConversationAnalyzer()


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="I'm feeling sad today and need to talk about my family",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="sad", intensity=0.8),
        input_analysis=InputAnalysis(
            raw_text="I'm feeling sad today",
            intent=Intent.SEEK_COMFORT,
            urgency=Urgency.HIGH,
            sentiment=Sentiment.VERY_NEGATIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=True,
            emotional_cues=["sad"],
            entities=["family"],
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
        emotion_tag="compassionate",
        confidence=0.85,
        tool_citations=[],
        metadata={},
        composition_latency_ms=50.0,
    )


class TestConversationAnalyzer:
    async def test_analyze_returns_conversation_analysis(
        self, analyzer, sample_context, sample_response
    ) -> None:
        result = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert isinstance(result, ConversationAnalysis)
        assert result.user_id == "test-user-1"

    async def test_analyze_extracts_entities(
        self, analyzer, sample_context, sample_response
    ) -> None:
        result = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert "family" in result.entities

    async def test_analyze_extracts_sentiment(
        self, analyzer, sample_context, sample_response
    ) -> None:
        result = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert result.sentiment == "very_negative"

    async def test_analyze_extracts_intent(
        self, analyzer, sample_context, sample_response
    ) -> None:
        result = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert result.intent == "seek_comfort"

    async def test_analyze_extracts_emotional_state(
        self, analyzer, sample_context, sample_response
    ) -> None:
        result = await analyzer.analyze(
            context=sample_context,
            response=sample_response,
        )
        assert result.emotional_state == "sad"

    async def test_analyze_extracts_trust_signals(
        self, analyzer
    ) -> None:
        context = Context(
            user_message="I trust you and I feel safe with you",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="happy", intensity=0.5),
            input_analysis=InputAnalysis(
                raw_text="I trust you",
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
            memories=[],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        result = await analyzer.analyze(
            context=context,
            response=BrainResponse(
                parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0
            ),
        )
        assert len(result.trust_signals) > 0

    async def test_analyze_extracts_relationship_keywords(
        self, analyzer
    ) -> None:
        context = Context(
            user_message="I love you and I trust you",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="happy", intensity=0.5),
            input_analysis=InputAnalysis(
                raw_text="I love you",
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
            memories=[],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        result = await analyzer.analyze(
            context=context,
            response=BrainResponse(
                parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0
            ),
        )
        assert len(result.relationship_keywords) > 0

    async def test_analyze_extracts_timeline_keywords(
        self, analyzer
    ) -> None:
        context = Context(
            user_message="I graduated from university and moved to a new city",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="happy", intensity=0.5),
            input_analysis=InputAnalysis(
                raw_text="I graduated",
                intent=Intent.SHARE_EXPERIENCE,
                urgency=Urgency.LOW,
                sentiment=Sentiment.POSITIVE,
                conversation_type=ConversationType.CONTINUATION,
                is_question=False,
                is_command=False,
                is_follow_up=False,
                memory_worthy=True,
                emotional_cues=[],
                entities=["university"],
            ),
            memories=[],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        result = await analyzer.analyze(
            context=context,
            response=BrainResponse(
                parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0
            ),
        )
        assert len(result.timeline_keywords) > 0

    async def test_analyze_extracts_goals(
        self, analyzer
    ) -> None:
        context = Context(
            user_message="I want to learn Python and I'm working on it",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="motivated", intensity=0.6),
            input_analysis=InputAnalysis(
                raw_text="I want to learn Python",
                intent=Intent.ASK_QUESTION,
                urgency=Urgency.LOW,
                sentiment=Sentiment.POSITIVE,
                conversation_type=ConversationType.CONTINUATION,
                is_question=True,
                is_command=False,
                is_follow_up=False,
                memory_worthy=False,
                emotional_cues=[],
                entities=["Python"],
            ),
            memories=[],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        result = await analyzer.analyze(
            context=context,
            response=BrainResponse(
                parts=[], emotion_tag="neutral", confidence=0.7, metadata={}, composition_latency_ms=10.0
            ),
        )
        assert len(result.goals_mentioned) > 0

    async def test_analyze_extracts_stress_indicators(
        self, analyzer
    ) -> None:
        context = Context(
            user_message="I'm really stressed and overwhelmed today",
            user_id="test-user-1",
            emotional_state=EmotionalState(mood="anxious", intensity=0.9),
            input_analysis=InputAnalysis(
                raw_text="I'm stressed",
                intent=Intent.EMOTIONAL_VENT,
                urgency=Urgency.HIGH,
                sentiment=Sentiment.VERY_NEGATIVE,
                conversation_type=ConversationType.CONTINUATION,
                is_question=False,
                is_command=False,
                is_follow_up=False,
                memory_worthy=True,
                emotional_cues=["stressed", "overwhelmed"],
                entities=[],
            ),
            memories=[],
            tool_outputs={},
            user_profile=UserProfile(user_id="test-user-1"),
            conversation_history=[],
        )
        result = await analyzer.analyze(
            context=context,
            response=BrainResponse(
                parts=[], emotion_tag="compassionate", confidence=0.8, metadata={}, composition_latency_ms=10.0
            ),
        )
        assert len(result.stress_indicators) > 0