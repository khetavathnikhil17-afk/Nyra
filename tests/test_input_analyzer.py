"""Tests for brain.input_analyzer module."""

import pytest
from brain.input_analyzer import InputAnalyzer
from brain.interfaces import (
    ConversationType,
    Intent,
    Sentiment,
    Urgency,
)


@pytest.fixture
def analyzer():
    return InputAnalyzer()


# ============================================================
# Intent classification
# ============================================================


@pytest.mark.asyncio
async def test_greeting_detection(analyzer):
    result = await analyzer.analyze("Hey!", "user1")
    assert result.intent == Intent.GREET


@pytest.mark.asyncio
async def test_farewell_detection(analyzer):
    result = await analyzer.analyze("Goodnight!", "user1")
    assert result.intent == Intent.FAREWELL


@pytest.mark.asyncio
async def test_question_detection(analyzer):
    result = await analyzer.analyze("What time is it?", "user1")
    assert result.intent == Intent.ASK_QUESTION
    assert result.is_question is True


@pytest.mark.asyncio
async def test_comfort_seeking(analyzer):
    result = await analyzer.analyze("I feel so sad and lonely today", "user1")
    assert result.intent == Intent.SEEK_COMFORT


@pytest.mark.asyncio
async def test_flirt_detection(analyzer):
    result = await analyzer.analyze("You look so cute today", "user1")
    assert result.intent == Intent.FLIRT


@pytest.mark.asyncio
async def test_command_detection(analyzer):
    result = await analyzer.analyze("Search for pizza places near me", "user1")
    assert result.intent == Intent.COMMAND
    assert result.is_command is True


@pytest.mark.asyncio
async def test_casual_chat_default(analyzer):
    result = await analyzer.analyze("I went to the store", "user1")
    assert result.intent == Intent.CASUAL_CHAT


# ============================================================
# Sentiment
# ============================================================


@pytest.mark.asyncio
async def test_positive_sentiment(analyzer):
    result = await analyzer.analyze("I'm so happy and grateful today", "user1")
    assert result.sentiment in (Sentiment.POSITIVE, Sentiment.VERY_POSITIVE)


@pytest.mark.asyncio
async def test_negative_sentiment(analyzer):
    result = await analyzer.analyze("I'm sad and angry and frustrated", "user1")
    assert result.sentiment in (Sentiment.NEGATIVE, Sentiment.VERY_NEGATIVE)


@pytest.mark.asyncio
async def test_neutral_sentiment(analyzer):
    result = await analyzer.analyze("The weather is okay today", "user1")
    assert result.sentiment == Sentiment.NEUTRAL


# ============================================================
# Urgency
# ============================================================


@pytest.mark.asyncio
async def test_urgent_detection(analyzer):
    result = await analyzer.analyze("Emergency! I need help right now!", "user1")
    assert result.urgency == Urgency.CRITICAL


@pytest.mark.asyncio
async def test_low_urgency(analyzer):
    result = await analyzer.analyze("Relax, when you can do this", "user1")
    assert result.urgency == Urgency.LOW


# ============================================================
# Conversation type
# ============================================================


@pytest.mark.asyncio
async def test_opening_detection(analyzer):
    result = await analyzer.analyze("Hello!", "user1")
    assert result.conversation_type == ConversationType.OPENING


@pytest.mark.asyncio
async def test_closing_detection(analyzer):
    result = await analyzer.analyze("Bye bye!", "user1")
    assert result.conversation_type == ConversationType.CLOSING


@pytest.mark.asyncio
async def test_follow_up_detection(analyzer):
    result = await analyzer.analyze("Also, tell me more about that", "user1")
    assert result.is_follow_up is True


# ============================================================
# Emotional cues
# ============================================================


@pytest.mark.asyncio
async def test_emotional_cues_extracted(analyzer):
    result = await analyzer.analyze("I'm feeling anxious and worried", "user1")
    assert "anxious" in result.emotional_cues
    assert "worried" in result.emotional_cues


@pytest.mark.asyncio
async def test_no_emotional_cues(analyzer):
    result = await analyzer.analyze("I went to the store", "user1")
    assert len(result.emotional_cues) == 0


# ============================================================
# Memory worthiness
# ============================================================


@pytest.mark.asyncio
async def test_emotional_vent_is_memory_worthy(analyzer):
    result = await analyzer.analyze("I feel so hurt and betrayed", "user1")
    assert result.memory_worthy is True


@pytest.mark.asyncio
async def test_long_message_is_memory_worthy(analyzer):
    msg = " ".join(["word"] * 35)
    result = await analyzer.analyze(msg, "user1")
    assert result.memory_worthy is True


# ============================================================
# Edge cases
# ============================================================


@pytest.mark.asyncio
async def test_empty_message(analyzer):
    result = await analyzer.analyze("", "user1")
    assert result.intent == Intent.CASUAL_CHAT
    assert result.raw_text == ""


@pytest.mark.asyncio
async def test_very_long_message(analyzer):
    msg = " ".join(["word"] * 200)
    result = await analyzer.analyze(msg, "user1")
    assert result.intent is not None


@pytest.mark.asyncio
async def test_entities_extracted(analyzer):
    result = await analyzer.analyze('I talked to John at the Store yesterday', "user1")
    assert len(result.entities) > 0


@pytest.mark.asyncio
async def test_latency_recorded(analyzer):
    result = await analyzer.analyze("Hello", "user1")
    assert result.analysis_latency_ms >= 0
