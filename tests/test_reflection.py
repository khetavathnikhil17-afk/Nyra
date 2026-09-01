"""Tests for brain.reflection module."""

import pytest
from brain.reflection import ReflectionEngine
from brain.interfaces import (
    BrainResponse,
    Context,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    OutputModality,
    ReasoningStrategy,
    ReflectionResult,
    ResponsePart,
    Sentiment,
    Urgency,
    ConversationType,
    UserProfile,
)


@pytest.fixture
def engine():
    return ReflectionEngine()


def _make_context(
    message="I feel sad today",
    intent=Intent.SEEK_COMFORT,
    sentiment=Sentiment.NEGATIVE,
    entities=None,
    memories=None,
    memory_worthy=True,
    emotional_cues=None,
):
    return Context(
        user_message=message,
        user_id="user1",
        conversation_history=[],
        memories=memories or [],
        user_profile=UserProfile(user_id="user1"),
        emotional_state=EmotionalState(mood="sad_quiet", intensity=0.7),
        tool_outputs={},
        input_analysis=InputAnalysis(
            raw_text=message,
            intent=intent,
            urgency=Urgency.MEDIUM,
            sentiment=sentiment,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=memory_worthy,
            emotional_cues=emotional_cues if emotional_cues is not None else ["sad"],
            entities=entities or [],
        ),
    )


def _make_response(text="I'm here for you.", strategy=ReasoningStrategy.EMOTIONAL_SUPPORT):
    return BrainResponse(
        parts=[ResponsePart(modality=OutputModality.TEXT, content=text)],
        emotion_tag="compassionate",
        confidence=0.8,
    )


# ============================================================
# Basic reflection
# ============================================================


@pytest.mark.asyncio
async def test_reflect_returns_result(engine):
    ctx = _make_context()
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert isinstance(result, ReflectionResult)


@pytest.mark.asyncio
async def test_what_happened_describes_exchange(engine):
    ctx = _make_context()
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert len(result.what_happened) > 0
    assert "seek" in result.what_happened.lower() or "comfort" in result.what_happened.lower()


# ============================================================
# Learnings
# ============================================================


@pytest.mark.asyncio
async def test_learnings_from_emotional_cues(engine):
    ctx = _make_context()
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert any("sad" in l.lower() for l in result.what_was_learned)


@pytest.mark.asyncio
async def test_learnings_from_entities(engine):
    ctx = _make_context(entities=["John", "Tokyo"])
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert any("John" in l or "Tokyo" in l for l in result.what_was_learned)


@pytest.mark.asyncio
async def test_learnings_from_question(engine):
    ctx = _make_context(
        message="What is the meaning of life?",
        intent=Intent.ASK_QUESTION,
        sentiment=Sentiment.NEUTRAL,
    )
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert any("asked" in l.lower() for l in result.what_was_learned)


# ============================================================
# Memory storage decision
# ============================================================


@pytest.mark.asyncio
async def test_comfort_exchange_stored(engine):
    ctx = _make_context(intent=Intent.SEEK_COMFORT)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.should_store_memory is True


@pytest.mark.asyncio
async def test_strong_sentiment_stored(engine):
    ctx = _make_context(sentiment=Sentiment.VERY_POSITIVE)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.should_store_memory is True


@pytest.mark.asyncio
async def test_entities_stored(engine):
    ctx = _make_context(entities=["Alice"])
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.should_store_memory is True


@pytest.mark.asyncio
async def test_casual_neutral_not_stored(engine):
    ctx = _make_context(
        message="ok",
        intent=Intent.CASUAL_CHAT,
        sentiment=Sentiment.NEUTRAL,
        memory_worthy=False,
        emotional_cues=[],
    )
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.should_store_memory is False


# ============================================================
# Importance scoring
# ============================================================


@pytest.mark.asyncio
async def test_importance_comfort_high(engine):
    ctx = _make_context(intent=Intent.SEEK_COMFORT, sentiment=Sentiment.VERY_NEGATIVE)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.importance_score >= 0.5


@pytest.mark.asyncio
async def test_importance_casual_low(engine):
    ctx = _make_context(
        message="ok",
        intent=Intent.CASUAL_CHAT,
        sentiment=Sentiment.NEUTRAL,
    )
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.importance_score < 0.5


@pytest.mark.asyncio
async def test_importance_bounds(engine):
    ctx = _make_context()
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert 0.0 <= result.importance_score <= 1.0


# ============================================================
# Relationship impact
# ============================================================


@pytest.mark.asyncio
async def test_positive_sentiment_positive_impact(engine):
    ctx = _make_context(sentiment=Sentiment.VERY_POSITIVE)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.relationship_impact > 0


@pytest.mark.asyncio
async def test_negative_sentiment_negative_impact(engine):
    ctx = _make_context(sentiment=Sentiment.VERY_NEGATIVE)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.relationship_impact < 0


# ============================================================
# Reminders and revisit topics
# ============================================================


@pytest.mark.asyncio
async def test_comfort_reminder(engine):
    ctx = _make_context(intent=Intent.SEEK_COMFORT)
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert len(result.future_reminders) > 0


@pytest.mark.asyncio
async def test_entities_in_reminders(engine):
    ctx = _make_context(entities=["Bob"])
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert any("Bob" in r for r in result.future_reminders)


@pytest.mark.asyncio
async def test_reflection_latency(engine):
    ctx = _make_context()
    resp = _make_response()
    result = await engine.reflect(ctx, resp)
    assert result.reflection_latency_ms >= 0
