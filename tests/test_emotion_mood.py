"""Tests for emotion.mood module."""

import pytest
from emotion.mood import MoodEngine
from emotion.interfaces import EmotionCategory, MoodType


@pytest.fixture
def engine():
    return MoodEngine()


def test_get_mood_creates(engine):
    mood = engine.get_mood("user1")
    assert mood.mood_type == MoodType.NEUTRAL


def test_get_mood_caches(engine):
    m1 = engine.get_mood("user1")
    m2 = engine.get_mood("user1")
    assert m1 is m2


def test_update_mood_joy(engine):
    mood = engine.update_mood("user1", EmotionCategory.JOY, 0.8)
    assert mood.mood_type in (MoodType.CONTENT, MoodType.EUPHORIC, MoodType.ENERGETIC)
    assert mood.influence_count == 1


def test_update_mood_sadness(engine):
    mood = engine.update_mood("user1", EmotionCategory.SADNESS, 0.8)
    assert mood.mood_type in (MoodType.MELANCHOLY, MoodType.REFLECTIVE)


def test_update_mood_anger(engine):
    mood = engine.update_mood("user1", EmotionCategory.ANGER, 0.8)
    assert mood.mood_type in (MoodType.IRRITABLE, MoodType.ENERGETIC)


def test_update_mood_from_sentiment_positive(engine):
    mood = engine.update_mood_from_sentiment("user1", "positive", 0.5)
    assert mood.influence_count == 1


def test_update_mood_from_sentiment_negative(engine):
    mood = engine.update_mood_from_sentiment("user1", "negative", 0.5)
    assert mood.influence_count == 1


def test_apply_natural_decay(engine):
    engine.set_mood_directly("user1", MoodType.CONTENT, 0.8)
    mood = engine.apply_natural_decay("user1")
    assert mood.intensity <= 0.8


def test_set_mood_directly(engine):
    mood = engine.set_mood_directly("user1", MoodType.EUPHORIC, 0.9)
    assert mood.mood_type == MoodType.EUPHORIC
    assert mood.intensity == 0.9


def test_get_mood_influence_on_vector(engine):
    engine.set_mood_directly("user1", MoodType.CONTENT, 0.8)
    vec = engine.get_mood_influence_on_vector("user1")
    assert vec.valence > 0  # Content mood → positive valence


def test_get_mood_label(engine):
    engine.set_mood_directly("user1", MoodType.EUPHORIC, 0.5)
    label = engine.get_mood_label("user1")
    assert label == "euphoric"


def test_get_mood_label_neutral(engine):
    label = engine.get_mood_label("user1")
    assert label == "comfortable_quiet"


def test_to_dict_from_dict(engine):
    engine.set_mood_directly("user1", MoodType.CONTENT, 0.6)
    d = engine.to_dict("user1")
    engine2 = MoodEngine()
    mood = engine2.from_dict("user1", d)
    assert mood.mood_type == MoodType.CONTENT
    assert mood.intensity == 0.6


def test_multiple_influences(engine):
    engine.update_mood("user1", EmotionCategory.JOY, 0.5)
    engine.update_mood("user1", EmotionCategory.JOY, 0.5)
    mood = engine.get_mood("user1")
    assert mood.influence_count == 2
