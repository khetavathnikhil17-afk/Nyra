"""Tests for emotion.relationship module."""

import pytest
from emotion.relationship import RelationshipEmotionEngine
from emotion.interfaces import RelationshipPhase


@pytest.fixture
def engine():
    return RelationshipEmotionEngine()


def test_get_state_creates(engine):
    state = engine.get_state("user1")
    assert state.phase == RelationshipPhase.STRANGER


def test_get_state_caches(engine):
    s1 = engine.get_state("user1")
    s2 = engine.get_state("user1")
    assert s1 is s2


def test_record_interaction_positive(engine):
    state = engine.record_interaction(
        "user1", is_positive=True, sentiment="positive",
    )
    assert state.positive_interactions == 1
    assert state.trust_level > 0.3


def test_record_interaction_negative(engine):
    state = engine.record_interaction(
        "user1", is_positive=False, sentiment="negative",
    )
    assert state.negative_interactions == 1


def test_shared_experience(engine):
    state = engine.record_interaction(
        "user1", is_positive=True, shared_experience=True,
    )
    assert state.shared_experiences == 1
    assert state.trust_level > 0.3


def test_inside_joke(engine):
    state = engine.record_interaction(
        "user1", is_positive=True, inside_joke=True,
    )
    assert state.comfort_level > 0.2


def test_vulnerability(engine):
    state = engine.record_interaction(
        "user1", is_positive=True, vulnerability=True,
    )
    assert state.trust_level > 0.3


def test_phase_progression(engine):
    # Many positive interactions should progress the phase
    for _ in range(30):
        engine.record_interaction(
            "user1", is_positive=True, shared_experience=True,
        )
    state = engine.get_state("user1")
    assert state.phase.value in ("familiar", "close", "intimate", "deep_bond")


def test_get_emotion_bias(engine):
    engine.record_interaction("user1", is_positive=True, sentiment="positive")
    bias = engine.get_emotion_bias("user1")
    assert bias.valence > 0  # Trust → positive bias


def test_get_intimacy_modifiers(engine):
    engine.record_interaction("user1", is_positive=True)
    mods = engine.get_intimacy_modifiers("user1")
    assert "trust" in mods
    assert "comfort" in mods
    assert "phase" in mods


def test_get_intimacy_level(engine):
    level = engine.get_intimacy_level("user1")
    assert 1 <= level <= 10


def test_get_relationship_days(engine):
    days = engine.get_relationship_days("user1")
    assert days >= 0


def test_to_dict_from_dict(engine):
    engine.record_interaction("user1", is_positive=True)
    d = engine.to_dict("user1")
    engine2 = RelationshipEmotionEngine()
    state = engine2.from_dict("user1", d)
    assert state.positive_interactions == 1


def test_has_state(engine):
    assert not engine.has_state("user1")
    engine.get_state("user1")
    assert engine.has_state("user1")
