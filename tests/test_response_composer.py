"""Tests for brain.response_composer module."""

import pytest
from brain.response_composer import ResponseComposer
from brain.interfaces import (
    Context,
    EmotionalState,
    ExecutionPlan,
    InputAnalysis,
    Intent,
    OutputModality,
    ReasoningOutput,
    ReasoningStrategy,
    Sentiment,
    Urgency,
    ConversationType,
    UserProfile,
)


@pytest.fixture
def composer():
    return ResponseComposer()


def _make_context(
    mood="comfortable_quiet",
    intensity=0.5,
    sentiment=Sentiment.NEUTRAL,
    intent=Intent.CASUAL_CHAT,
    message="Hello",
):
    return Context(
        user_message=message,
        user_id="user1",
        conversation_history=[],
        memories=[],
        user_profile=UserProfile(user_id="user1"),
        emotional_state=EmotionalState(mood=mood, intensity=intensity),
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
            memory_worthy=False,
            emotional_cues=[],
            entities=[],
        ),
    )


def _make_reasoning(strategy=ReasoningStrategy.DIRECT_RESPONSE, confidence=0.7):
    return ReasoningOutput(
        strategy=strategy,
        confidence=confidence,
        needs_memory=False,
        needs_search=False,
        needs_tools=False,
        tool_names=[],
        reasoning_chain=[],
    )


# ============================================================
# Basic composition
# ============================================================


@pytest.mark.asyncio
async def test_compose_returns_brain_response(composer):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.primary_text != ""
    assert result.confidence > 0


@pytest.mark.asyncio
async def test_compose_has_text_part(composer):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    text_parts = [p for p in result.parts if p.modality == OutputModality.TEXT]
    assert len(text_parts) >= 1


# ============================================================
# Strategy-based responses
# ============================================================


@pytest.mark.asyncio
async def test_emotional_support_response(composer):
    ctx = _make_context(
        mood="sad_quiet",
        sentiment=Sentiment.NEGATIVE,
        intent=Intent.SEEK_COMFORT,
    )
    reasoning = _make_reasoning(strategy=ReasoningStrategy.EMOTIONAL_SUPPORT)
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    text = result.primary_text.lower()
    assert any(w in text for w in ["here", "hear", "sorry", "hard"])


@pytest.mark.asyncio
async def test_playful_response(composer):
    ctx = _make_context(intent=Intent.FLIRT)
    reasoning = _make_reasoning(strategy=ReasoningStrategy.PLAYFUL_BANTER)
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.primary_text != ""


@pytest.mark.asyncio
async def test_greeting_response(composer):
    ctx = _make_context(intent=Intent.GREET)
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.primary_text != ""


@pytest.mark.asyncio
async def test_tool_chain_response_with_results(composer):
    ctx = _make_context()
    reasoning = _make_reasoning(strategy=ReasoningStrategy.TOOL_CHAIN)
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(
        ctx, reasoning, plan, tool_results={"get_weather": "72°F Sunny"}
    )
    assert "72°F" in result.primary_text or "found" in result.primary_text.lower()


# ============================================================
# Emotion tag
# ============================================================


@pytest.mark.asyncio
async def test_emotion_tag_sad(composer):
    ctx = _make_context(mood="sad_quiet", intensity=0.8)
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.emotion_tag is not None


@pytest.mark.asyncio
async def test_emotion_tag_low_intensity(composer):
    ctx = _make_context(intensity=0.2)
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.emotion_tag == "neutral"


# ============================================================
# Citations and metadata
# ============================================================


@pytest.mark.asyncio
async def test_tool_citations(composer):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(
        ctx, reasoning, plan, tool_results={"search_web": "results"}
    )
    assert len(result.tool_citations) > 0


@pytest.mark.asyncio
async def test_metadata_populated(composer):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert "strategy" in result.metadata
    assert "mood" in result.metadata


# ============================================================
# Confidence
# ============================================================


@pytest.mark.asyncio
async def test_confidence_from_reasoning(composer):
    ctx = _make_context()
    reasoning = _make_reasoning(confidence=0.9)
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert result.confidence >= 0.8


@pytest.mark.asyncio
async def test_confidence_bounds(composer):
    ctx = _make_context()
    reasoning = _make_reasoning(confidence=0.5)
    plan = ExecutionPlan(steps=[])
    result = await composer.compose(ctx, reasoning, plan)
    assert 0.1 <= result.confidence <= 1.0
