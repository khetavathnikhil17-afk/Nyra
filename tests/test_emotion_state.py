"""Tests for emotion.state module."""

import pytest
from emotion.state import EmotionalStateManager
from emotion.interfaces import EmotionCategory, EmotionVector


@pytest.fixture
def manager():
    return EmotionalStateManager()


def test_get_state_creates(manager):
    state = manager.get_state("user1")
    assert state.user_id == "user1"
    assert state.current_emotion == EmotionCategory.NEUTRAL


def test_get_state_caches(manager):
    s1 = manager.get_state("user1")
    s2 = manager.get_state("user1")
    assert s1 is s2


def test_get_state_different_users(manager):
    s1 = manager.get_state("user1")
    s2 = manager.get_state("user2")
    assert s1 is not s2


def test_update_valence(manager):
    state = manager.update_valence("user1", 0.3)
    assert state.emotion_vector.valence == pytest.approx(0.3, abs=0.01)


def test_update_valence_clamps(manager):
    state = manager.update_valence("user1", 2.0)
    assert state.emotion_vector.valence <= 1.0
    state = manager.update_valence("user1", -2.0)
    assert state.emotion_vector.valence >= -1.0


def test_update_arousal(manager):
    initial = manager.get_state("user1").emotion_vector.arousal
    state = manager.update_arousal("user1", 0.4)
    assert state.emotion_vector.arousal == pytest.approx(initial + 0.4, abs=0.01)


def test_update_intensity(manager):
    state = manager.update_intensity("user1", 0.8)
    assert state.intensity == 0.8


def test_update_energy(manager):
    state = manager.update_energy("user1", 0.3)
    assert state.energy_level == pytest.approx(0.8, abs=0.01)


def test_update_engagement(manager):
    initial = manager.get_state("user1").social_engagement
    state = manager.update_engagement("user1", 0.2)
    assert state.social_engagement == pytest.approx(initial + 0.2, abs=0.01)


def test_update_confidence(manager):
    state = manager.update_confidence("user1", 0.15)
    assert state.confidence == pytest.approx(0.65, abs=0.01)


def test_update_stability(manager):
    state = manager.update_stability("user1", -0.2)
    assert state.stability == pytest.approx(0.5, abs=0.01)


def test_apply_energy_decay(manager):
    manager.update_intensity("user1", 0.9)
    state = manager.apply_energy_decay("user1")
    assert state.energy_level < 0.5


def test_apply_engagement_decay(manager):
    manager.update_engagement("user1", 0.5)
    initial = manager.get_state("user1").social_engagement
    state = manager.apply_engagement_decay("user1")
    assert state.social_engagement < initial


def test_apply_energy_recovery(manager):
    manager.update_energy("user1", -0.4)
    state = manager.apply_energy_recovery("user1")
    assert state.energy_level > 0.1


def test_set_mood_label(manager):
    state = manager.set_mood_label("user1", "happy")
    assert state.mood_label == "happy"


def test_set_special_fields(manager):
    state = manager.set_special_fields(
        "user1",
        sexual_tension=0.7,
        bleed_active="crying",
        abandonment_stage="worried",
    )
    assert state.sexual_tension == 0.7
    assert state.bleed_active == "crying"
    assert state.abandonment_stage == "worried"


def test_to_brain_emotional_state(manager):
    manager.set_mood_label("user1", "sad")
    manager.update_intensity("user1", 0.8)
    d = manager.to_brain_emotional_state("user1")
    assert d["mood"] == "sad"
    assert d["intensity"] == 0.8
    assert "cycle_phase" in d
    assert "abandonment_stage" in d


def test_has_state(manager):
    assert not manager.has_state("user1")
    manager.get_state("user1")
    assert manager.has_state("user1")


def test_remove_state(manager):
    manager.get_state("user1")
    assert manager.remove_state("user1")
    assert not manager.has_state("user1")
    assert not manager.remove_state("user1")


def test_get_all_user_ids(manager):
    manager.get_state("user1")
    manager.get_state("user2")
    ids = manager.get_all_user_ids()
    assert "user1" in ids
    assert "user2" in ids
