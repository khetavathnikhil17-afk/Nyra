"""Tests for emotion.engine module — the central coordinator."""

import pytest
from emotion.engine import EmotionEngine
from emotion.interfaces import (
    EmotionCategory,
    EmotionInteraction,
    EmotionSnapshot,
    EmotionVector,
    MoodType,
)


@pytest.fixture
def engine():
    return EmotionEngine()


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
# get_state (ContextEngine duck-typed interface)
# ============================================================


@pytest.mark.asyncio
async def test_get_state_returns_snapshot(engine):
    state = await engine.get_state("user1")
    assert isinstance(state, EmotionSnapshot)
    assert state.user_id == "user1"


@pytest.mark.asyncio
async def test_get_state_consistent(engine):
    s1 = await engine.get_state("user1")
    s2 = await engine.get_state("user1")
    assert s1 is s2


# ============================================================
# update_state
# ============================================================


@pytest.mark.asyncio
async def test_update_state_positive(engine):
    interaction = EmotionInteraction(
        user_message="I love this!",
        user_id="user1",
        sentiment="positive",
        intent="share_experience",
        is_positive_interaction=True,
    )
    state = await engine.update_state("user1", interaction)
    assert isinstance(state, EmotionSnapshot)
    assert state.emotion_vector.valence > 0 or state.energy_level > 0.3


@pytest.mark.asyncio
async def test_update_state_negative(engine):
    interaction = EmotionInteraction(
        user_message="I'm so sad today",
        user_id="user1",
        sentiment="negative",
        intent="seek_comfort",
        is_positive_interaction=False,
    )
    state = await engine.update_state("user1", interaction)
    assert isinstance(state, EmotionSnapshot)


@pytest.mark.asyncio
async def test_update_state_builds_familiarity(engine):
    interaction = EmotionInteraction(
        user_message="hello",
        user_id="user1",
        sentiment="neutral",
        intent="greet",
        is_positive_interaction=True,
    )
    await engine.update_state("user1", interaction)
    rel = engine.relationship_engine.get_state("user1")
    assert rel.familiarity_level > 0.1


@pytest.mark.asyncio
async def test_update_state_records_conversation(engine):
    interaction = EmotionInteraction(
        user_message="hello",
        user_id="user1",
        sentiment="positive",
        intent="greet",
    )
    await engine.update_state("user1", interaction)
    rel = engine.relationship_engine.get_state("user1")
    assert rel.conversation_count == 1


@pytest.mark.asyncio
async def test_update_state_energy_changes(engine):
    interaction = EmotionInteraction(
        user_message="hello!",
        user_id="user1",
        sentiment="positive",
        intent="greet",
        is_positive_interaction=True,
        conversation_quality=0.8,
    )
    state = await engine.update_state("user1", interaction)
    assert state.energy_level > 0.3


@pytest.mark.asyncio
async def test_update_state_confidence_builds(engine):
    interaction = EmotionInteraction(
        user_message="hello!",
        user_id="user1",
        sentiment="positive",
        intent="greet",
        is_positive_interaction=True,
    )
    state = await engine.update_state("user1", interaction)
    assert state.confidence > 0.5


# ============================================================
# Integration helpers
# ============================================================


@pytest.mark.asyncio
async def test_get_brain_emotional_state(engine):
    d = engine.get_brain_emotional_state("user1")
    assert isinstance(d, dict)
    assert "mood" in d
    assert "intensity" in d
    assert "abandonment_stage" in d


@pytest.mark.asyncio
async def test_get_personality_context(engine):
    d = engine.get_personality_context("user1")
    assert isinstance(d, dict)
    assert "mood" in d
    assert "emotional_intensity" in d


@pytest.mark.asyncio
async def test_get_emotion_metadata(engine):
    meta = engine.get_emotion_metadata("user1")
    assert "emotion_engine" in meta
    assert "valence" in meta["emotion_engine"]


# ============================================================
# state_updater callback
# ============================================================


@pytest.mark.asyncio
async def test_state_updater(engine):
    await engine.state_updater("user1", mood_shift=0.1)
    state = engine.get_snapshot("user1")
    assert isinstance(state, EmotionSnapshot)


# ============================================================
# Direct manipulation
# ============================================================


def test_set_emotion_directly(engine):
    state = engine.set_emotion_directly(
        "user1", valence=0.8, arousal=0.9, intensity=0.95,
    )
    assert state.emotion_vector.valence == 0.8
    assert state.intensity == 0.95


def test_set_emotion_mood_type(engine):
    state = engine.set_emotion_directly(
        "user1", mood_type=MoodType.EUPHORIC,
    )
    assert state.mood.mood_type == MoodType.EUPHORIC


# ============================================================
# Subsystem access
# ============================================================


def test_has_state_manager(engine):
    assert engine.state_manager is not None


def test_has_mood_engine(engine):
    assert engine.mood_engine is not None


def test_has_transition_engine(engine):
    assert engine.transition_engine is not None


def test_has_regulator(engine):
    assert engine.regulator is not None


def test_has_relationship_engine(engine):
    assert engine.relationship_engine is not None


# ============================================================
# Serialization
# ============================================================


def test_to_dict(engine):
    d = engine.to_dict("user1")
    assert "snapshot" in d
    assert "mood" in d
    assert "relationship" in d


def test_from_dict(engine):
    engine.set_emotion_directly("user1", valence=0.5)
    d = engine.to_dict("user1")
    engine2 = EmotionEngine()
    engine2.from_dict("user1", d)
    state = engine2.get_snapshot("user1")
    assert state.emotion_vector.valence == 0.5
