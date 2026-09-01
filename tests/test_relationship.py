"""Tests for memory.relationship module."""

import time
import pytest
from memory.relationship import RelationshipEngine
from memory.interfaces import RelationshipPhase, RelationshipState


@pytest.fixture
def engine():
    return RelationshipEngine()


@pytest.fixture
def initial_state():
    return RelationshipState(user_id="user1")


# ============================================================
# Basic analysis
# ============================================================


@pytest.mark.asyncio
async def test_analyze_returns_state(engine, initial_state):
    result = await engine.analyze_exchange(
        initial_state, "Hello!", "Hi there!",
    )
    assert isinstance(result, RelationshipState)
    assert result.conversation_count == 1


@pytest.mark.asyncio
async def test_conversation_count_increments(engine, initial_state):
    await engine.analyze_exchange(initial_state, "msg1", "resp1")
    await engine.analyze_exchange(initial_state, "msg2", "resp2")
    assert initial_state.conversation_count == 2


# ============================================================
# Shared experiences
# ============================================================


@pytest.mark.asyncio
async def test_shared_experience_detected(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "We went to the park together today",
        "That sounds wonderful!",
    )
    assert initial_state.shared_experiences == 1


@pytest.mark.asyncio
async def test_no_shared_experience(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "I went to the store",
        "Nice!",
    )
    assert initial_state.shared_experiences == 0


# ============================================================
# Inside jokes
# ============================================================


@pytest.mark.asyncio
async def test_inside_joke_detected(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "Remember when we talked about cats?",
        "Haha yes!",
    )
    assert len(initial_state.inside_jokes) == 1


@pytest.mark.asyncio
async def test_no_inside_joke(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "Normal message",
        "Ok",
    )
    assert len(initial_state.inside_jokes) == 0


# ============================================================
# Important dates
# ============================================================


@pytest.mark.asyncio
async def test_important_date_detected(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "My birthday is coming up next week",
        "Happy early birthday!",
    )
    assert "birthday" in initial_state.important_dates


@pytest.mark.asyncio
async def test_no_date(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "Just a normal day",
        "Ok",
    )
    assert len(initial_state.important_dates) == 0


# ============================================================
# Milestones
# ============================================================


@pytest.mark.asyncio
async def test_milestone_detected(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "I finally graduated from college!",
        "Congratulations!",
    )
    assert len(initial_state.milestones) == 1


# ============================================================
# Affection
# ============================================================


@pytest.mark.asyncio
async def test_affection_detected(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "I love you so much",
        "You mean a lot to me too",
    )
    assert "love" in initial_state.affection_terms_used


@pytest.mark.asyncio
async def test_no_affection(engine, initial_state):
    await engine.analyze_exchange(
        initial_state,
        "The meeting is at 3pm",
        "Got it",
    )
    assert len(initial_state.affection_terms_used) == 0


# ============================================================
# Trust updates
# ============================================================


@pytest.mark.asyncio
async def test_positive_sentiment_builds_trust(engine, initial_state):
    old_trust = initial_state.trust_level
    await engine.analyze_exchange(
        initial_state,
        "I feel happy today",
        "That's great!",
        sentiment="positive",
        emotional_intensity=0.5,
    )
    assert initial_state.trust_level > old_trust


@pytest.mark.asyncio
async def test_negative_sentiment_reduces_trust(engine, initial_state):
    initial_state.trust_level = 0.5
    await engine.analyze_exchange(
        initial_state,
        "I feel terrible",
        "I'm sorry",
        sentiment="negative",
    )
    assert initial_state.trust_level < 0.5


# ============================================================
# Intimacy updates
# ============================================================


@pytest.mark.asyncio
async def test_vulnerability_builds_intimacy(engine, initial_state):
    old_intimacy = initial_state.intimacy_level
    await engine.analyze_exchange(
        initial_state,
        "I'm scared about the future",
        "It's going to be ok",
        emotional_intensity=0.8,
    )
    assert initial_state.intimacy_level > old_intimacy


@pytest.mark.asyncio
async def test_bond_keywords_build_intimacy(engine, initial_state):
    old_intimacy = initial_state.intimacy_level
    await engine.analyze_exchange(
        initial_state,
        "You make me feel safe and comfortable",
        "I'm glad",
    )
    assert initial_state.intimacy_level > old_intimacy


# ============================================================
# Phase transitions
# ============================================================


@pytest.mark.asyncio
async def test_stranger_to_acquaintance(engine, initial_state):
    assert initial_state.phase == RelationshipPhase.STRANGER
    # Multiple positive exchanges should progress
    for i in range(20):
        await engine.analyze_exchange(
            initial_state,
            "I love our time together, you understand me so well",
            "You mean a lot to me",
            sentiment="positive",
            emotional_intensity=0.8,
        )
    assert initial_state.phase.value in (
        "acquaintance", "friend", "close_friend", "intimate", "deep_bond",
    )


@pytest.mark.asyncio
async def test_no_demotion(engine, initial_state):
    initial_state.phase = RelationshipPhase.FRIEND
    initial_state.trust_level = 0.5
    initial_state.intimacy_level = 0.5
    # Negative exchange shouldn't demote
    await engine.analyze_exchange(
        initial_state,
        "I'm angry",
        "I'm sorry",
        sentiment="negative",
    )
    assert initial_state.phase.value in ("friend", "close_friend", "intimate", "deep_bond")


# ============================================================
# Bond strength
# ============================================================


def test_bond_strength_empty():
    state = RelationshipState(user_id="user1")
    assert state.bond_strength == 0.0


def test_bond_strength_full():
    state = RelationshipState(
        user_id="user1",
        trust_level=1.0,
        intimacy_level=1.0,
        shared_experiences=50,
        conversation_count=100,
        inside_jokes=["j1", "j2", "j3", "j4", "j5",
                       "j6", "j7", "j8", "j9", "j10"],
    )
    assert state.bond_strength > 0.8
    assert state.bond_strength <= 1.0


# ============================================================
# State serialization
# ============================================================


def test_to_dict_from_dict():
    state = RelationshipState(
        user_id="user1",
        phase=RelationshipPhase.CLOSE_FRIEND,
        trust_level=0.7,
        intimacy_level=0.6,
        shared_experiences=15,
        inside_jokes=["joke1"],
        milestones=["graduated"],
    )
    d = state.to_dict()
    restored = RelationshipState.from_dict(d)
    assert restored.user_id == "user1"
    assert restored.phase == RelationshipPhase.CLOSE_FRIEND
    assert restored.trust_level == 0.7
    assert restored.shared_experiences == 15
    assert restored.inside_jokes == ["joke1"]
