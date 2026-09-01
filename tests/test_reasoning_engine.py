"""Tests for brain.reasoning_engine module."""

import pytest
from brain.reasoning_engine import ReasoningEngine
from brain.interfaces import (
    ConversationTurn,
    Context,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    ReasoningStrategy,
    Sentiment,
    Urgency,
    ConversationType,
    UserProfile,
)


@pytest.fixture
def engine():
    return ReasoningEngine()


def _make_context(
    intent=Intent.CASUAL_CHAT,
    sentiment=Sentiment.NEUTRAL,
    is_question=False,
    memories=None,
    mood="comfortable_quiet",
    intensity=0.5,
    message="Hello",
):
    return Context(
        user_message=message,
        user_id="user1",
        conversation_history=[],
        memories=memories or [],
        user_profile=UserProfile(user_id="user1"),
        emotional_state=EmotionalState(mood=mood, intensity=intensity),
        tool_outputs={},
        input_analysis=InputAnalysis(
            raw_text=message,
            intent=intent,
            urgency=Urgency.MEDIUM,
            sentiment=sentiment,
            conversation_type=ConversationType.CONTINUATION,
            is_question=is_question,
            is_command=False,
            is_follow_up=False,
            memory_worthy=False,
            emotional_cues=[],
            entities=[],
        ),
    )


# ============================================================
# Strategy selection
# ============================================================


@pytest.mark.asyncio
async def test_emotional_support_strategy(engine):
    ctx = _make_context(
        intent=Intent.SEEK_COMFORT,
        sentiment=Sentiment.NEGATIVE,
    )
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.EMOTIONAL_SUPPORT


@pytest.mark.asyncio
async def test_flirt_strategy(engine):
    ctx = _make_context(intent=Intent.FLIRT)
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.PLAYFUL_BANTER


@pytest.mark.asyncio
async def test_tool_chain_strategy(engine):
    ctx = _make_context(intent=Intent.COMMAND)
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.TOOL_CHAIN


@pytest.mark.asyncio
async def test_search_strategy(engine):
    ctx = _make_context(is_question=True, memories=[])
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.SEARCH_REQUIRED


@pytest.mark.asyncio
async def test_memory_based_strategy(engine):
    ctx = _make_context(
        is_question=True,
        memories=[
            MemoryItem(id="1", content="t", category="c", importance=0.5, created_at=""),
            MemoryItem(id="2", content="u", category="c", importance=0.5, created_at=""),
        ],
    )
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.MEMORY_BASED


@pytest.mark.asyncio
async def test_direct_response_default(engine):
    ctx = _make_context()
    result = await engine.reason(ctx)
    assert result.strategy == ReasoningStrategy.DIRECT_RESPONSE


# ============================================================
# Confidence
# ============================================================


@pytest.mark.asyncio
async def test_confidence_with_memories(engine):
    ctx = _make_context(
        memories=[MemoryItem(id="1", content="t", category="c", importance=0.5, created_at="")],
        intent=Intent.ASK_QUESTION,
    )
    result = await engine.reason(ctx)
    assert result.confidence > 0.5


@pytest.mark.asyncio
async def test_confidence_bounds(engine):
    ctx = _make_context()
    result = await engine.reason(ctx)
    assert 0.1 <= result.confidence <= 1.0


# ============================================================
# Resource decisions
# ============================================================


@pytest.mark.asyncio
async def test_needs_memory(engine):
    ctx = _make_context(intent=Intent.SEEK_COMFORT, sentiment=Sentiment.NEGATIVE)
    result = await engine.reason(ctx)
    assert result.needs_memory is True


@pytest.mark.asyncio
async def test_needs_tools_for_command(engine):
    ctx = _make_context(intent=Intent.COMMAND)
    result = await engine.reason(ctx)
    assert result.needs_tools is True


@pytest.mark.asyncio
async def test_tool_names_weather(engine):
    ctx = _make_context(
        intent=Intent.COMMAND,
        message="What's the weather in Tokyo?",
    )
    result = await engine.reason(ctx)
    assert "get_weather" in result.tool_names


# ============================================================
# Reasoning chain
# ============================================================


@pytest.mark.asyncio
async def test_reasoning_chain_populated(engine):
    ctx = _make_context(intent=Intent.ASK_QUESTION, is_question=True)
    result = await engine.reason(ctx)
    assert len(result.reasoning_chain) > 0
    assert any("Intent:" in step for step in result.reasoning_chain)


@pytest.mark.asyncio
async def test_latency_recorded(engine):
    ctx = _make_context()
    result = await engine.reason(ctx)
    assert result.reasoning_latency_ms >= 0
