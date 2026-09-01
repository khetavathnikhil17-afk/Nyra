"""Tests for the Relationship Engine."""

from __future__ import annotations

import pytest

from brain.relationship_engine import RelationshipEngine
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    Context,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def engine() -> RelationshipEngine:
    return RelationshipEngine()


@pytest.fixture
def sample_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="I'm feeling sad today",
        user_id="test-user-1",
        emotional_state="sad",
        intent="seek_comfort",
        entities=["family"],
        sentiment="very_negative",
        topics=["family", "emotion"],
        trust_signals=["i trust"],
        relationship_keywords=["love", "safe"],
        timeline_keywords=["today"],
        memory_keywords=["remember"],
        routine_keywords=[],
        milestone_keywords=[],
        personal_info_keywords=["family"],
        stress_indicators=["sad", "stressed"],
        goals_mentioned=[],
        achievements_mentioned=[],
    )


@pytest.fixture
def sample_response() -> BrainResponse:
    return BrainResponse(
        parts=[],
        emotion_tag="compassionate",
        confidence=0.8,
        tool_citations=[],
        metadata={},
        composition_latency_ms=50.0,
    )


class TestRelationshipEngine:
    async def test_update_relationship_returns_metrics(
        self, engine, sample_analysis, sample_response
    ) -> None:
        result = await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
            response=sample_response,
            emotional_impact=0.1,
        )
        assert result.user_id == "test-user-1"
        assert isinstance(result.trust, float)
        assert isinstance(result.comfort, float)

    async def test_get_relationship_returns_default(self, engine) -> None:
        result = await engine.get_relationship("new-user")
        assert result.user_id == "new-user"
        assert result.trust == 0.0
        assert result.conversation_count == 0

    async def test_get_relationship_returns_stored(
        self, engine, sample_analysis, sample_response
    ) -> None:
        await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
            response=sample_response,
            emotional_impact=0.1,
        )
        result = await engine.get_relationship("test-user-1")
        assert result.conversation_count == 1

    async def test_get_history_returns_list(self, engine) -> None:
        history = await engine.get_relationship_history("test-user-1")
        assert isinstance(history, list)

    async def test_reset_relationship(self, engine, sample_analysis, sample_response) -> None:
        await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
            response=sample_response,
        )
        await engine.reset_relationship("test-user-1")
        result = await engine.get_relationship("test-user-1")
        assert result.conversation_count == 0

    async def test_bulk_update(
        self, engine, sample_analysis, sample_response
    ) -> None:
        await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
            response=sample_response,
        )
        result = await engine.bulk_update(
            user_id="test-user-1",
            updates={"trust": 0.8, "comfort": 0.7},
        )
        assert result.trust == 0.8
        assert result.comfort == 0.7

    async def test_trust_increases_with_positive_sentiment(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I'm so happy!",
            user_id="test-user-1",
            sentiment="very_positive",
            intent="casual_chat",
            trust_signals=["i trust"],
        )
        result = await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=analysis,
            response=BrainResponse(parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0),
            emotional_impact=0.0,
        )
        assert result.trust > 0.0

    async def test_relationship_phase_evolution(
        self, engine, sample_analysis, sample_response
    ) -> None:
        for _ in range(60):
            await engine.update_relationship(
                user_id="test-user-1",
                conversation_analysis=sample_analysis,
                response=sample_response,
                emotional_impact=0.1,
            )
        result = await engine.get_relationship("test-user-1")
        assert result.conversation_count >= 50

    async def test_shared_experiences_incremented(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I had a great day at work",
            user_id="test-user-1",
            sentiment="positive",
            intent="share_experience",
            entities=["work"],
        )
        result = await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=analysis,
            response=BrainResponse(parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0),
        )
        assert result.shared_experiences >= 1

    async def test_inside_jokes_detected(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="Remember when we joked about that time?",
            user_id="test-user-1",
            sentiment="positive",
            intent="casual_chat",
        )
        result = await engine.update_relationship(
            user_id="test-user-1",
            conversation_analysis=analysis,
            response=BrainResponse(parts=[], emotion_tag="joyful", confidence=0.8, metadata={}, composition_latency_ms=10.0),
        )
        assert len(result.inside_jokes) > 0