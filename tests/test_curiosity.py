"""Tests for personality.curiosity module."""

import pytest
from personality.curiosity import CuriosityEngine
from personality.interfaces import (
    CuriosityTrigger,
    PersonalityContext,
)


@pytest.fixture
def engine():
    return CuriosityEngine()


@pytest.mark.asyncio
async def test_evaluate_returns_triggers(engine):
    ctx = PersonalityContext(user_message="I went to Paris")
    result = await engine.evaluate(ctx, {"curiosity": 0.7, "empathy": 0.5})
    assert isinstance(result, list)
    assert all(isinstance(t, CuriosityTrigger) for t in result)


@pytest.mark.asyncio
async def test_share_experience_triggers(engine):
    ctx = PersonalityContext(
        user_message="I went to Paris last week",
        intent="share_experience",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.8, "empathy": 0.5})
    assert CuriosityTrigger.NEW_INTEREST in result


@pytest.mark.asyncio
async def test_emotional_signal(engine):
    ctx = PersonalityContext(
        user_message="I feel so happy about this",
        intent="seek_comfort",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.5, "empathy": 0.8})
    assert CuriosityTrigger.EMOTIONAL_EXPLORATION in result


@pytest.mark.asyncio
async def test_no_trigger_greeting(engine):
    ctx = PersonalityContext(
        user_message="hi",
        intent="greeting",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.5, "empathy": 0.5})
    assert CuriosityTrigger.NEW_INTEREST not in result
    assert CuriosityTrigger.EMOTIONAL_EXPLORATION not in result


@pytest.mark.asyncio
async def test_clarification_needed(engine):
    ctx = PersonalityContext(
        user_message="i think maybe it was okay",
        intent="general",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.8, "empathy": 0.5})
    assert CuriosityTrigger.CLARIFICATION in result


@pytest.mark.asyncio
async def test_follow_up_signal(engine):
    ctx = PersonalityContext(
        user_message="and then we went to the park",
        intent="share_experience",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.5, "empathy": 0.5})
    assert CuriosityTrigger.FOLLOW_UP in result


@pytest.mark.asyncio
async def test_deep_dive_signal(engine):
    ctx = PersonalityContext(
        user_message="the reason is that I was feeling overwhelmed",
        intent="share_experience",
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.5, "empathy": 0.5})
    assert CuriosityTrigger.TOPIC_DEEP_DIVE in result


@pytest.mark.asyncio
async def test_memory_revisit_trigger(engine):
    ctx = PersonalityContext(
        user_message="hello again",
        intent="greet",
        memories_available=3,
        conversation_turn_count=6,
    )
    result = await engine.evaluate(ctx, {"curiosity": 0.5, "empathy": 0.5})
    assert CuriosityTrigger.MEMORY_REVISIT in result


@pytest.mark.asyncio
async def test_should_ask_question_farewell(engine):
    ctx = PersonalityContext(user_message="bye", intent="farewell")
    result = await engine.evaluate(ctx, {"curiosity": 0.9, "empathy": 0.9})
    assert engine.should_ask_question(
        ctx, {"curiosity": 0.9, "empathy": 0.9}, result,
    ) is False


@pytest.mark.asyncio
async def test_should_ask_question_curious(engine):
    ctx = PersonalityContext(
        user_message="I went hiking",
        intent="share_experience",
        conversation_turn_count=2,
    )
    triggers = await engine.evaluate(ctx, {"curiosity": 0.9, "empathy": 0.5})
    assert engine.should_ask_question(
        ctx, {"curiosity": 0.9, "empathy": 0.5}, triggers,
    ) is True


@pytest.mark.asyncio
async def test_question_style_gentle(engine):
    ctx = PersonalityContext(emotional_intensity=0.8)
    style = engine.get_question_style(
        context=ctx,
        traits={"empathy": 0.5, "curiosity": 0.5},
    )
    assert style == "gentle"


@pytest.mark.asyncio
async def test_question_style_rare(engine):
    ctx = PersonalityContext(intent="ask_question")
    style = engine.get_question_style(
        context=ctx,
        traits={"empathy": 0.5, "curiosity": 0.5},
    )
    assert style == "rare"


@pytest.mark.asyncio
async def test_question_style_socratic(engine):
    ctx = PersonalityContext()
    style = engine.get_question_style(
        context=ctx,
        traits={"empathy": 0.5, "curiosity": 0.9},
    )
    assert style == "Socratic"


@pytest.mark.asyncio
async def test_question_style_direct(engine):
    ctx = PersonalityContext()
    style = engine.get_question_style(
        context=ctx,
        traits={"empathy": 0.3, "curiosity": 0.3},
    )
    assert style == "direct"


def test_track_topic(engine):
    engine.track_topic("user1", "music")
    engine.track_topic("user1", "travel")
    candidates = engine.get_revisit_candidates("user1")
    assert "music" in candidates
    assert "travel" in candidates


def test_track_topic_no_duplicates(engine):
    engine.track_topic("user1", "music")
    engine.track_topic("user1", "music")
    candidates = engine.get_revisit_candidates("user1")
    assert candidates.count("music") == 1


def test_get_revisit_empty(engine):
    candidates = engine.get_revisit_candidates("unknown_user")
    assert candidates == []
