"""Tests for emotion.regulation module."""

import pytest
from emotion.regulation import EmotionRegulator
from emotion.interfaces import (
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    RegulationStrategy,
)


@pytest.fixture
def regulator():
    return EmotionRegulator()


def test_evaluate_returns_list(regulator):
    state = EmotionSnapshot()
    actions = regulator.evaluate("user1", state)
    assert isinstance(actions, list)


def test_dampen_high_intensity(regulator):
    state = EmotionSnapshot(intensity=0.95)
    actions = regulator.evaluate("user1", state)
    assert any(a.strategy == RegulationStrategy.DAMPEN for a in actions)


def test_amplify_low_intensity_with_mood(regulator):
    state = EmotionSnapshot(
        intensity=0.03,
        mood=state_emotion("content"),
    )
    actions = regulator.evaluate("user1", state)
    assert any(a.strategy == RegulationStrategy.AMPLIFY for a in actions)


def test_stabilize_high_arousal_low_energy(regulator):
    state = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.0, arousal=0.8, dominance=0.5),
        energy_level=0.1,
    )
    actions = regulator.evaluate("user1", state)
    assert any(a.strategy == RegulationStrategy.STABILIZE for a in actions)


def test_apply_actions_dampen(regulator):
    from emotion.interfaces import RegulationAction
    state = EmotionSnapshot(intensity=0.8)
    action = RegulationAction(
        strategy=RegulationStrategy.DAMPEN,
        reason="test",
        magnitude=0.3,
    )
    result = regulator.apply_actions(state, [action])
    assert result.intensity < 0.8


def test_apply_actions_stabilize(regulator):
    from emotion.interfaces import RegulationAction
    state = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.5, dominance=0.5),
        stability=0.3,
    )
    action = RegulationAction(
        strategy=RegulationStrategy.STABILIZE,
        reason="test",
        magnitude=0.5,
    )
    result = regulator.apply_actions(state, [action])
    assert result.stability > 0.3


def test_record_state(regulator):
    state = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.5, dominance=0.5),
    )
    regulator.record_state("user1", state)
    history = regulator._get_history("user1")
    assert len(history) == 1


def test_oscillation_detection(regulator):
    # Create oscillating history — large swings that exceed 0.1 threshold
    for valence in [0.8, -0.8, 0.8, -0.8, 0.8]:
        state = EmotionSnapshot(
            emotion_vector=EmotionVector(
                valence=valence, arousal=0.5, dominance=0.5,
            ),
        )
        regulator.record_state("user1", state)

    # Proposed state swings back in opposite direction
    proposed = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=-0.8, arousal=0.5, dominance=0.5),
    )
    actions = regulator.evaluate("user1", proposed)
    assert any(a.strategy == RegulationStrategy.STABILIZE for a in actions)


def test_get_recent_actions(regulator):
    from emotion.interfaces import RegulationAction, RegulationStrategy
    log = regulator._get_action_log("user1")
    log.append(RegulationAction(strategy=RegulationStrategy.DAMPEN, reason="test"))
    actions = regulator.get_recent_actions("user1")
    assert len(actions) == 1


def state_emotion(mood_type_str: str) -> "MoodState":
    """Helper to create a MoodState."""
    from emotion.interfaces import MoodState, MoodType
    return MoodState(mood_type=MoodType(mood_type_str), intensity=0.5)
