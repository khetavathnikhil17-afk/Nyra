"""Tests for emotion.interfaces module."""

import pytest
from emotion.interfaces import (
    AffectiveConfig,
    EmotionCategory,
    EmotionInteraction,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
    MoodType,
    RelationshipEmotionState,
    RelationshipPhase,
    RegulationAction,
    RegulationStrategy,
    TransitionRule,
    TransitionType,
)


class TestEmotionVector:
    def test_construction_defaults(self):
        v = EmotionVector()
        assert v.valence == 0.0
        assert v.arousal == 0.0
        assert v.dominance == 0.5

    def test_construction_custom(self):
        v = EmotionVector(valence=0.8, arousal=0.6, dominance=0.7)
        assert v.valence == 0.8
        assert v.arousal == 0.6

    def test_category_joy(self):
        v = EmotionVector(valence=0.5, arousal=0.7, dominance=0.5)
        assert v.category == EmotionCategory.JOY

    def test_category_sadness(self):
        v = EmotionVector(valence=-0.5, arousal=0.3, dominance=0.5)
        assert v.category == EmotionCategory.SADNESS

    def test_category_anger(self):
        v = EmotionVector(valence=-0.5, arousal=0.8, dominance=0.5)
        assert v.category == EmotionCategory.ANGER

    def test_category_neutral(self):
        v = EmotionVector(valence=0.0, arousal=0.2, dominance=0.5)
        assert v.category == EmotionCategory.NEUTRAL

    def test_magnitude(self):
        v = EmotionVector(valence=1.0, arousal=0.0, dominance=0.5)
        assert v.magnitude() == pytest.approx(1.0, abs=0.01)

    def test_distance_to(self):
        v1 = EmotionVector(valence=0.0, arousal=0.0, dominance=0.5)
        v2 = EmotionVector(valence=1.0, arousal=0.0, dominance=0.5)
        assert v1.distance_to(v2) == pytest.approx(1.0, abs=0.01)

    def test_to_dict_roundtrip(self):
        v = EmotionVector(valence=0.3, arousal=0.6, dominance=0.7)
        d = v.to_dict()
        v2 = EmotionVector.from_dict(d)
        assert v2.valence == 0.3
        assert v2.arousal == 0.6
        assert v2.dominance == 0.7

    def test_from_dict_defaults(self):
        v = EmotionVector.from_dict({})
        assert v.valence == 0.0
        assert v.dominance == 0.5


class TestMoodState:
    def test_construction_defaults(self):
        m = MoodState()
        assert m.mood_type == MoodType.NEUTRAL
        assert m.intensity == 0.3

    def test_to_dict_roundtrip(self):
        m = MoodState(mood_type=MoodType.CONTENT, intensity=0.7)
        d = m.to_dict()
        m2 = MoodState.from_dict(d)
        assert m2.mood_type == MoodType.CONTENT
        assert m2.intensity == 0.7


class TestEmotionSnapshot:
    def test_construction_defaults(self):
        s = EmotionSnapshot()
        assert s.current_emotion == EmotionCategory.NEUTRAL
        assert s.intensity == 0.3
        assert s.mood_label == "comfortable_quiet"

    def test_to_dict_roundtrip(self):
        s = EmotionSnapshot(
            intensity=0.8,
            energy_level=0.7,
            confidence=0.6,
            mood_label="happy",
        )
        d = s.to_dict()
        s2 = EmotionSnapshot.from_dict(d)
        assert s2.intensity == 0.8
        assert s2.energy_level == 0.7
        assert s2.mood_label == "happy"


class TestEnums:
    def test_emotion_category_values(self):
        assert EmotionCategory.JOY.value == "joy"
        assert EmotionCategory.NEUTRAL.value == "neutral"

    def test_mood_type_values(self):
        assert MoodType.CONTENT.value == "content"
        assert MoodType.NEUTRAL.value == "neutral"

    def test_regulation_strategy_values(self):
        assert RegulationStrategy.DAMPEN.value == "dampen"
        assert RegulationStrategy.STABILIZE.value == "stabilize"

    def test_relationship_phase_values(self):
        assert RelationshipPhase.STRANGER.value == "stranger"
        assert RelationshipPhase.DEEP_BOND.value == "deep_bond"


class TestAffectiveConfig:
    def test_defaults(self):
        c = AffectiveConfig()
        assert c.transition_speed == 0.3
        assert c.oscillation_window == 5
        assert c.mood_decay_rate == 0.02
        assert c.confidence_baseline == 0.5

    def test_custom(self):
        c = AffectiveConfig(transition_speed=0.8, recovery_rate=0.2)
        assert c.transition_speed == 0.8
        assert c.recovery_rate == 0.2


class TestTransitionRule:
    def test_construction(self):
        r = TransitionRule(
            source=EmotionCategory.JOY,
            target=EmotionCategory.SADNESS,
        )
        assert r.source == EmotionCategory.JOY
        assert r.speed == 0.3

    def test_to_dict(self):
        r = TransitionRule(
            source=EmotionCategory.JOY,
            target=EmotionCategory.SADNESS,
        )
        d = r.to_dict()
        assert d["source"] == "joy"
        assert d["target"] == "sadness"


class TestRegulationAction:
    def test_construction(self):
        a = RegulationAction(
            strategy=RegulationStrategy.DAMPEN,
            reason="test",
        )
        assert a.strategy == RegulationStrategy.DAMPEN

    def test_to_dict(self):
        a = RegulationAction(
            strategy=RegulationStrategy.STABILIZE,
            reason="oscillation",
            magnitude=0.5,
        )
        d = a.to_dict()
        assert d["strategy"] == "stabilize"
        assert d["magnitude"] == 0.5


class TestEmotionInteraction:
    def test_defaults(self):
        i = EmotionInteraction()
        assert i.sentiment == "neutral"
        assert i.is_positive_interaction is True

    def test_custom(self):
        i = EmotionInteraction(
            user_message="hello",
            sentiment="positive",
            intent="greet",
        )
        assert i.user_message == "hello"
        assert i.intent == "greet"
