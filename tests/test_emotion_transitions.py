"""Tests for emotion.transitions module."""

import pytest
from emotion.transitions import TransitionEngine
from emotion.interfaces import (
    EmotionCategory,
    EmotionVector,
    TransitionRule,
    TransitionType,
)


@pytest.fixture
def engine():
    return TransitionEngine()


def test_has_default_rules(engine):
    rules = engine.get_all_rules()
    assert len(rules) > 0


def test_add_rule(engine):
    rule = TransitionRule(
        source=EmotionCategory.JOY,
        target=EmotionCategory.FEAR,
        speed=0.5,
    )
    engine.add_rule(rule)
    retrieved = engine.get_rule(EmotionCategory.JOY, EmotionCategory.FEAR)
    assert retrieved is not None
    assert retrieved.speed == 0.5


def test_remove_rule(engine):
    engine.add_rule(TransitionRule(
        source=EmotionCategory.JOY,
        target=EmotionCategory.FEAR,
    ))
    assert engine.remove_rule(EmotionCategory.JOY, EmotionCategory.FEAR)
    assert engine.get_rule(EmotionCategory.JOY, EmotionCategory.FEAR) is None
    assert not engine.remove_rule(EmotionCategory.JOY, EmotionCategory.FEAR)


def test_compute_transition_gradual(engine):
    current = EmotionVector(valence=0.0, arousal=0.2, dominance=0.5)
    target = EmotionVector(valence=0.8, arousal=0.2, dominance=0.5)
    result = engine.compute_transition(
        current, target,
        EmotionCategory.NEUTRAL, EmotionCategory.JOY,
    )
    # Should be between current and target
    assert 0.0 < result.valence < 0.8


def test_compute_transition_same_category(engine):
    current = EmotionVector(valence=0.5, arousal=0.5, dominance=0.5)
    target = EmotionVector(valence=0.5, arousal=0.5, dominance=0.5)
    result = engine.compute_transition(
        current, target,
        EmotionCategory.JOY, EmotionCategory.JOY,
    )
    # Same category with same target — no change
    assert result.valence == pytest.approx(0.5, abs=0.01)


def test_should_apply_transition(engine):
    assert engine.should_apply_transition(
        EmotionCategory.NEUTRAL, EmotionCategory.JOY,
    )


def test_should_not_apply_same(engine):
    assert not engine.should_apply_transition(
        EmotionCategory.JOY, EmotionCategory.JOY,
    )


def test_get_default_speed(engine):
    speed = engine.get_default_speed()
    assert 0.0 <= speed <= 1.0
