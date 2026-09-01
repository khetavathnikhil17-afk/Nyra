"""Tests for brain.context_engine module."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from brain.context_engine import ContextEngine
from brain.interfaces import (
    ConversationTurn,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    Sentiment,
    Urgency,
    ConversationType,
    UserProfile,
)


@pytest.fixture
def engine():
    return ContextEngine()


@pytest.fixture
def sample_analysis():
    return InputAnalysis(
        raw_text="I feel sad",
        intent=Intent.SEEK_COMFORT,
        urgency=Urgency.MEDIUM,
        sentiment=Sentiment.NEGATIVE,
        conversation_type=ConversationType.CONTINUATION,
        is_question=False,
        is_command=False,
        is_follow_up=False,
        memory_worthy=True,
        emotional_cues=["sad"],
        entities=[],
    )


@pytest.fixture
def sample_history():
    return [
        ConversationTurn(role="user", content="Hey"),
        ConversationTurn(role="assistant", content="Hey there!"),
    ]


# ============================================================
# Context building
# ============================================================


@pytest.mark.asyncio
async def test_build_context_basic(engine, sample_analysis, sample_history):
    ctx = await engine.build_context(
        user_message="I feel sad",
        user_id="user1",
        conversation_history=sample_history,
        input_analysis=sample_analysis,
    )
    assert ctx.user_message == "I feel sad"
    assert ctx.user_id == "user1"
    assert len(ctx.conversation_history) == 2
    assert ctx.input_analysis.intent == Intent.SEEK_COMFORT


@pytest.mark.asyncio
async def test_build_context_no_analysis(engine, sample_history):
    ctx = await engine.build_context(
        user_message="Hello",
        user_id="user1",
        conversation_history=sample_history,
    )
    assert ctx.input_analysis is not None
    assert ctx.input_analysis.intent is not None


@pytest.mark.asyncio
async def test_build_context_empty_history(engine, sample_analysis):
    ctx = await engine.build_context(
        user_message="Hey",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert ctx.conversation_history == []


@pytest.mark.asyncio
async def test_build_context_with_tool_outputs(engine, sample_analysis):
    ctx = await engine.build_context(
        user_message="What's the weather?",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
        tool_outputs={"get_weather": "72°F Sunny"},
    )
    assert ctx.tool_outputs["get_weather"] == "72°F Sunny"


# ============================================================
# Memory retrieval
# ============================================================


@pytest.mark.asyncio
async def test_memory_retrieval_with_store(sample_analysis):
    mock_store = AsyncMock()
    mock_store.search.return_value = [
        {"id": "1", "memory": "User likes pizza", "category": "preferences", "importance": 0.8}
    ]
    engine = ContextEngine(memory_store=mock_store)
    ctx = await engine.build_context(
        user_message="I like pizza",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert len(ctx.memories) == 1
    assert ctx.memories[0].content == "User likes pizza"


@pytest.mark.asyncio
async def test_memory_retrieval_failure_graceful(sample_analysis):
    mock_store = AsyncMock()
    mock_store.search.side_effect = Exception("Connection failed")
    engine = ContextEngine(memory_store=mock_store)
    ctx = await engine.build_context(
        user_message="test",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert ctx.memories == []


@pytest.mark.asyncio
async def test_no_memory_store(sample_analysis):
    engine = ContextEngine(memory_store=None)
    ctx = await engine.build_context(
        user_message="test",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert ctx.memories == []


# ============================================================
# Emotional state
# ============================================================


@pytest.mark.asyncio
async def test_emotional_state_default(sample_analysis):
    engine = ContextEngine(emotion_engine=None)
    ctx = await engine.build_context(
        user_message="test",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert ctx.emotional_state.mood == "comfortable_quiet"


@pytest.mark.asyncio
async def test_emotional_state_from_engine(sample_analysis):
    mock_emotion = AsyncMock()
    mock_emotion.get_state.return_value = EmotionalState(mood="sad_quiet", intensity=0.8)
    engine = ContextEngine(emotion_engine=mock_emotion)
    ctx = await engine.build_context(
        user_message="test",
        user_id="user1",
        conversation_history=[],
        input_analysis=sample_analysis,
    )
    assert ctx.emotional_state.mood == "sad_quiet"
    assert ctx.emotional_state.intensity == 0.8


# ============================================================
# History trimming
# ============================================================


@pytest.mark.asyncio
async def test_history_trimming(sample_analysis):
    engine = ContextEngine()
    long_history = [
        ConversationTurn(role="user", content=f"msg{i}: " + "word " * 500)
        for i in range(200)
    ]
    ctx = await engine.build_context(
        user_message="test",
        user_id="user1",
        conversation_history=long_history,
        input_analysis=sample_analysis,
        system_prompt_tokens=10000,
        response_tokens=10000,
    )
    assert len(ctx.conversation_history) < 200


# ============================================================
# Context string generation
# ============================================================


def test_context_string_basic():
    ctx = __import__("brain.interfaces", fromlist=["Context"]).Context(
        user_message="test",
        user_id="user1",
        conversation_history=[],
        memories=[],
        user_profile=UserProfile(user_id="user1", name="Nikhil", relationship_days=30),
        emotional_state=EmotionalState(mood="playful_light", intensity=0.6),
        tool_outputs={},
        input_analysis=InputAnalysis(
            raw_text="test",
            intent=Intent.CASUAL_CHAT,
            urgency=Urgency.MEDIUM,
            sentiment=Sentiment.NEUTRAL,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=False,
            emotional_cues=[],
            entities=[],
        ),
    )
    s = ctx.to_context_string()
    assert "Nikhil" in s
    assert "30 days" in s
    assert "playful light" in s
