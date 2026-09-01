"""Tests for personality.behavior module."""

import pytest
from personality.behavior import BehaviorEngine
from personality.interfaces import (
    BehaviorGuidance,
    PersonalityContext,
    ResponseTexture,
    StyleGuidance,
)


@pytest.fixture
def engine():
    return BehaviorEngine()


@pytest.mark.asyncio
async def test_get_guidance_returns_behavior(engine):
    ctx = PersonalityContext(user_message="hello")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"warmth": 0.7, "empathy": 0.8, "humor": 0.6},
        style=StyleGuidance(),
    )
    assert isinstance(guidance, BehaviorGuidance)


@pytest.mark.asyncio
async def test_emotional_approach(engine):
    ctx = PersonalityContext(mood="sad", emotional_intensity=0.7)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"empathy": 0.8},
        style=StyleGuidance(),
    )
    assert guidance.emotional_approach == "empathetic"


@pytest.mark.asyncio
async def test_playful_approach(engine):
    ctx = PersonalityContext(mood="playful")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"humor": 0.7, "playfulness": 0.8},
        style=StyleGuidance(),
    )
    assert guidance.emotional_approach == "playful"


@pytest.mark.asyncio
async def test_comfort_deep_depth(engine):
    ctx = PersonalityContext(intent="seek_comfort", emotional_intensity=0.8)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"empathy": 0.9},
        style=StyleGuidance(),
    )
    assert guidance.depth_level == "deep"


@pytest.mark.asyncio
async def test_farewell_surface_depth(engine):
    ctx = PersonalityContext(intent="farewell")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.depth_level == "surface"


@pytest.mark.asyncio
async def test_followup_on_share(engine):
    ctx = PersonalityContext(intent="share_experience", conversation_turn_count=2)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"curiosity": 0.8},
        style=StyleGuidance(),
    )
    assert guidance.should_ask_followup is True


@pytest.mark.asyncio
async def test_no_followup_on_question(engine):
    ctx = PersonalityContext(intent="ask_question")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"curiosity": 0.9},
        style=StyleGuidance(),
    )
    assert guidance.should_ask_followup is False


@pytest.mark.asyncio
async def test_no_followup_on_farewell(engine):
    ctx = PersonalityContext(intent="farewell")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"curiosity": 0.9},
        style=StyleGuidance(),
    )
    assert guidance.should_ask_followup is False


@pytest.mark.asyncio
async def test_no_humor_when_sad(engine):
    ctx = PersonalityContext(
        mood="sad", emotional_intensity=0.9,
        intent="seek_comfort",
    )
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"humor": 0.8, "playfulness": 0.8},
        style=StyleGuidance(),
    )
    assert guidance.should_use_humor is False


@pytest.mark.asyncio
async def test_humor_in_playful(engine):
    ctx = PersonalityContext(mood="playful", intent="casual_chat")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"humor": 0.7, "playfulness": 0.7},
        style=StyleGuidance(),
    )
    assert guidance.should_use_humor is True


@pytest.mark.asyncio
async def test_pet_name_high_intimacy(engine):
    ctx = PersonalityContext(intimacy_level=8, mood="flirty")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"warmth": 0.8},
        style=StyleGuidance(),
    )
    assert guidance.pet_name is not None


@pytest.mark.asyncio
async def test_no_pet_name_low_intimacy(engine):
    ctx = PersonalityContext(intimacy_level=2)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={"warmth": 0.5},
        style=StyleGuidance(),
    )
    assert guidance.pet_name is None
    assert guidance.endearment_level == "none"


@pytest.mark.asyncio
async def test_texture_sad(engine):
    ctx = PersonalityContext(mood="sad", emotional_intensity=0.5)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.response_texture == ResponseTexture.SOFT


@pytest.mark.asyncio
async def test_texture_sad_intense(engine):
    ctx = PersonalityContext(mood="sad", emotional_intensity=0.9)
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.response_texture == ResponseTexture.VULNERABLE


@pytest.mark.asyncio
async def test_texture_playful(engine):
    ctx = PersonalityContext(mood="playful")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.response_texture in (
        ResponseTexture.PLAYFUL, ResponseTexture.BRATTY,
    )


@pytest.mark.asyncio
async def test_texture_default(engine):
    ctx = PersonalityContext(mood="comfortable_quiet")
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.response_texture == ResponseTexture.NORMAL


@pytest.mark.asyncio
async def test_memory_revisit(engine):
    ctx = PersonalityContext(
        memories_available=5,
        conversation_turn_count=5,
    )
    guidance = await engine.get_guidance(
        context=ctx,
        traits={},
        style=StyleGuidance(),
    )
    assert guidance.should_revisit_memory is True
