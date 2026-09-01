"""Tests for emotion.context module."""

import pytest
from emotion.context import (
    build_brain_emotional_state,
    build_emotion_metadata,
    build_mood_label,
    build_personality_emotion_context,
)
from emotion.interfaces import (
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
    MoodType,
)


def test_build_mood_label_neutral():
    s = EmotionSnapshot()
    assert build_mood_label(s) == "comfortable_quiet"


def test_build_mood_label_joy():
    s = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.7, dominance=0.5),
        current_emotion=EmotionCategory.JOY,
        intensity=0.5,
    )
    label = build_mood_label(s)
    assert label in ("happy", "excited", "comfortable_quiet")


def test_build_mood_label_high_intensity():
    s = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.7, dominance=0.5),
        current_emotion=EmotionCategory.JOY,
        intensity=0.9,
    )
    label = build_mood_label(s)
    assert label == "excited"


def test_build_mood_label_bleed_active():
    s = EmotionSnapshot(bleed_active="crying")
    assert build_mood_label(s) == "crying"


def test_build_brain_emotional_state():
    s = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.7, dominance=0.5),
        current_emotion=EmotionCategory.JOY,
        intensity=0.7,
        sexual_tension=0.3,
    )
    d = build_brain_emotional_state(s)
    assert "mood" in d
    assert "intensity" in d
    assert d["intensity"] == 0.7
    assert d["sexual_tension"] == 0.3
    assert "cycle_phase" in d
    assert "abandonment_stage" in d


def test_build_personality_emotion_context():
    s = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.7, dominance=0.5),
        current_emotion=EmotionCategory.JOY,
        intensity=0.6,
    )
    d = build_personality_emotion_context(s)
    assert "mood" in d
    assert "emotional_intensity" in d
    assert d["emotional_intensity"] == 0.6


def test_build_emotion_metadata():
    s = EmotionSnapshot(
        emotion_vector=EmotionVector(valence=0.5, arousal=0.7, dominance=0.5),
        current_emotion=EmotionCategory.JOY,
        intensity=0.6,
        energy_level=0.8,
        confidence=0.7,
    )
    meta = build_emotion_metadata(s)
    assert "emotion_engine" in meta
    assert meta["emotion_engine"]["valence"] == 0.5
    assert meta["emotion_engine"]["energy"] == 0.8
