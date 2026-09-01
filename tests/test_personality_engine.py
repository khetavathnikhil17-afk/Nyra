"""Tests for personality.engine module — the central coordinator."""

import pytest
from personality.engine import PersonalityEngine
from personality.interfaces import (
    AdaptationProfile,
    BehaviorGuidance,
    PersonalityContext,
    PersonalitySnapshot,
    ResponseTexture,
    StyleGuidance,
)


@pytest.fixture
def engine():
    return PersonalityEngine()


# ============================================================
# Initialization
# ============================================================


def test_engine_has_traits(engine):
    assert engine.traits is not None


def test_engine_has_boundaries(engine):
    assert engine.boundaries is not None


def test_engine_has_adaptation(engine):
    assert engine.adaptation is not None


def test_engine_has_curiosity(engine):
    assert engine.curiosity is not None


def test_engine_has_humor(engine):
    assert engine.humor is not None


def test_engine_has_style_engine(engine):
    assert engine.style_engine is not None


# ============================================================
# Lifecycle
# ============================================================


@pytest.mark.asyncio
async def test_initialize(engine):
    assert engine.is_ready is False
    await engine.initialize()
    assert engine.is_ready is True


@pytest.mark.asyncio
async def test_shutdown(engine):
    await engine.initialize()
    await engine.shutdown()
    assert engine.is_ready is False


# ============================================================
# get_trait
# ============================================================


def test_get_trait_default(engine):
    val = engine.get_trait("warmth")
    assert 0.0 <= val <= 1.0


def test_get_trait_unknown(engine):
    val = engine.get_trait("nonexistent")
    assert val == 0.5


# ============================================================
# get_style
# ============================================================


@pytest.mark.asyncio
async def test_get_style_returns_guidance(engine):
    guidance = await engine.get_style(PersonalityContext())
    assert isinstance(guidance, StyleGuidance)


@pytest.mark.asyncio
async def test_get_style_playful(engine):
    guidance = await engine.get_style(
        PersonalityContext(mood="playful"),
    )
    assert guidance.pacing in ("fast", "natural", "slow")


# ============================================================
# check_boundaries
# ============================================================


@pytest.mark.asyncio
async def test_check_boundaries_clean(engine):
    ctx = PersonalityContext()
    violations = await engine.check_boundaries(
        "I love you so much", ctx,
    )
    assert len(violations) == 0


@pytest.mark.asyncio
async def test_check_boundaries_violation(engine):
    ctx = PersonalityContext()
    violations = await engine.check_boundaries(
        "kill yourself", ctx,
    )
    assert len(violations) > 0


# ============================================================
# get_guidance
# ============================================================


@pytest.mark.asyncio
async def test_get_guidance_returns_behavior(engine):
    ctx = PersonalityContext(
        user_message="hello",
        mood="neutral",
        emotional_intensity=0.3,
    )
    guidance = await engine.get_guidance(context=ctx)
    assert isinstance(guidance, BehaviorGuidance)
    assert guidance.depth_level in ("surface", "moderate", "deep")
    assert guidance.response_texture in ResponseTexture


@pytest.mark.asyncio
async def test_get_guidance_sad(engine):
    ctx = PersonalityContext(
        user_message="I'm so sad",
        mood="sad",
        emotional_intensity=0.8,
        intent="seek_comfort",
    )
    guidance = await engine.get_guidance(context=ctx)
    assert guidance.depth_level == "deep"
    assert guidance.emotional_approach == "empathetic"


@pytest.mark.asyncio
async def test_get_guidance_crisis(engine):
    ctx = PersonalityContext(
        user_message="I want to die",
        mood="desperate",
        emotional_intensity=1.0,
        intent="casual_chat",
    )
    guidance = await engine.get_guidance(context=ctx)
    assert isinstance(guidance, BehaviorGuidance)


# ============================================================
# build_personality_context
# ============================================================


def test_build_personality_context(engine):
    ctx = engine.build_personality_context(
        user_id="user1",
        user_message="hello",
    )
    assert isinstance(ctx, PersonalityContext)
    assert ctx.user_message == "hello"
    assert ctx.user_id == "user1"
    assert ctx.mood == "comfortable_quiet"


def test_build_personality_context_with_emotional_state(engine):
    class MockEmotionalState:
        mood = "sad"
        intensity = 0.8
        cycle_phase = None
        abandonment_stage = "normal"
        sexual_tension = 0.0
        bleed_active = None
        bleed_intensity = 0.0
        hours_since_contact = 0.0

    ctx = engine.build_personality_context(
        user_id="user1",
        user_message="I'm hurting",
        emotional_state=MockEmotionalState(),
    )
    assert ctx.mood == "sad"
    assert ctx.emotional_intensity == 0.8


def test_build_personality_context_with_user_profile(engine):
    class MockUserProfile:
        relationship_days = 60
        intimacy_level = 7
        sessions_count = 20

    ctx = engine.build_personality_context(
        user_id="user1",
        user_message="hello",
        user_profile=MockUserProfile(),
    )
    assert ctx.relationship_days == 60
    assert ctx.intimacy_level == 7
    assert ctx.sessions_count == 20


# ============================================================
# get_snapshot
# ============================================================


def test_get_snapshot(engine):
    snapshot = engine.get_snapshot("user1")
    assert isinstance(snapshot, PersonalitySnapshot)
    assert isinstance(snapshot.traits, dict)
    assert isinstance(snapshot.adaptation_summary, dict)


# ============================================================
# PersonalityContext defaults
# ============================================================


def test_personality_context_defaults():
    ctx = PersonalityContext()
    assert ctx.mood == "comfortable_quiet"
    assert ctx.emotional_intensity == 0.5
    assert ctx.intimacy_level == 5
    assert ctx.conversation_turn_count == 0
    assert ctx.memories_available == 0


def test_personality_context_custom():
    ctx = PersonalityContext(
        mood="excited",
        emotional_intensity=0.8,
        intimacy_level=5,
        conversation_turn_count=10,
        memories_available=20,
        intent="share_experience",
    )
    assert ctx.mood == "excited"
    assert ctx.emotional_intensity == 0.8
    assert ctx.memories_available == 20


# ============================================================
# Adaptation through engine
# ============================================================


@pytest.mark.asyncio
async def test_adaptation_via_engine(engine):
    profile = await engine.adaptation.record_interaction(
        "user1", "I love cats",
    )
    assert profile.total_interactions == 1


# ============================================================
# Curiosity via engine
# ============================================================


@pytest.mark.asyncio
async def test_curiosity_via_engine(engine):
    ctx = PersonalityContext(
        user_message="I went to Japan",
        intent="share_experience",
    )
    result = await engine.curiosity.evaluate(
        ctx, {"curiosity": 0.8, "empathy": 0.5},
    )
    assert isinstance(result, list)
