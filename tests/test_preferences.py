"""Tests for memory.preferences module."""

import pytest
from memory.preferences import PreferenceEngine
from memory.interfaces import UserPreferences


@pytest.fixture
def engine():
    return PreferenceEngine()


# ============================================================
# Basic extraction
# ============================================================


@pytest.mark.asyncio
async def test_extract_returns_tuple(engine):
    prefs, signals = await engine.extract_preferences("Hello world")
    assert isinstance(prefs, UserPreferences)
    assert isinstance(signals, list)


@pytest.mark.asyncio
async def test_empty_content(engine):
    prefs, signals = await engine.extract_preferences("")
    assert prefs.preferences == {}
    assert signals == []


# ============================================================
# Food preferences
# ============================================================


@pytest.mark.asyncio
async def test_food_positive(engine):
    prefs, signals = await engine.extract_preferences(
        "I love sushi and ramen",
        user_id="user1",
    )
    assert "food" in prefs.preferences
    assert any("sushi" in s.lower() or "ramen" in s.lower() for s in signals)


@pytest.mark.asyncio
async def test_food_negative(engine):
    prefs, signals = await engine.extract_preferences(
        "I hate pizza and pasta",
        user_id="user1",
    )
    assert "food" in prefs.preferences
    food_prefs = prefs.preferences["food"]
    assert any("[dislike]" in p for p in food_prefs)


# ============================================================
# Music preferences
# ============================================================


@pytest.mark.asyncio
async def test_music_positive(engine):
    prefs, signals = await engine.extract_preferences(
        "I enjoy listening to jazz music",
        user_id="user1",
    )
    assert "music" in prefs.preferences


@pytest.mark.asyncio
async def test_music_favorite(engine):
    prefs, signals = await engine.extract_preferences(
        "My favorite artist is Miles Davis",
        user_id="user1",
    )
    assert "music" in prefs.preferences


# ============================================================
# Coding preferences
# ============================================================


@pytest.mark.asyncio
async def test_coding_preference(engine):
    prefs, signals = await engine.extract_preferences(
        "I prefer Python over JavaScript for coding",
        user_id="user1",
    )
    assert "coding" in prefs.preferences


@pytest.mark.asyncio
async def test_coding_tool(engine):
    prefs, signals = await engine.extract_preferences(
        "I'm a fan of VSCode for programming",
        user_id="user1",
    )
    assert "coding" in prefs.preferences or "tools" in prefs.preferences


# ============================================================
# Movie preferences
# ============================================================


@pytest.mark.asyncio
async def test_movie_preference(engine):
    prefs, signals = await engine.extract_preferences(
        "I love watching horror movies on Netflix",
        user_id="user1",
    )
    assert "movies" in prefs.preferences


# ============================================================
# Work preferences
# ============================================================


@pytest.mark.asyncio
async def test_work_preference(engine):
    prefs, signals = await engine.extract_preferences(
        "I prefer working remotely from home",
        user_id="user1",
    )
    assert "work" in prefs.preferences


# ============================================================
# Learning preferences
# ============================================================


@pytest.mark.asyncio
async def test_learning_preference(engine):
    prefs, signals = await engine.extract_preferences(
        "I enjoy learning through online courses and tutorials",
        user_id="user1",
    )
    assert "learning" in prefs.preferences


# ============================================================
# Lifestyle preferences
# ============================================================


@pytest.mark.asyncio
async def test_lifestyle_preference(engine):
    prefs, signals = await engine.extract_preferences(
        "I love morning exercise and yoga routines",
        user_id="user1",
    )
    assert "lifestyle" in prefs.preferences


# ============================================================
# Confidence tracking
# ============================================================


@pytest.mark.asyncio
async def test_confidence_increases_with_repetition(engine):
    prefs = UserPreferences(user_id="user1")
    for _ in range(5):
        prefs, _ = await engine.extract_preferences(
            "I love sushi", prefs, "user1",
        )
    assert prefs.confidence.get("food", 0) > 0.5


@pytest.mark.asyncio
async def test_mention_count_increases(engine):
    prefs = UserPreferences(user_id="user1")
    for _ in range(3):
        prefs, _ = await engine.extract_preferences(
            "I love pizza", prefs, "user1",
        )
    assert prefs.mention_count.get("food", 0) >= 3


# ============================================================
# Existing preferences
# ============================================================


@pytest.mark.asyncio
async def test_updates_existing(engine):
    prefs = UserPreferences(user_id="user1")
    prefs, _ = await engine.extract_preferences(
        "I love sushi", prefs, "user1",
    )
    prefs, _ = await engine.extract_preferences(
        "I love ramen too", prefs, "user1",
    )
    food = prefs.preferences.get("food", [])
    assert len(food) >= 1


# ============================================================
# Top preferences
# ============================================================


def test_get_top_preferences_empty(engine):
    prefs = UserPreferences(user_id="user1")
    top = engine.get_top_preferences(prefs, "food")
    assert top == []


def test_get_top_preferences_limit(engine):
    prefs = UserPreferences(
        user_id="user1",
        preferences={"food": ["a", "b", "c", "d", "e", "f"]},
    )
    top = engine.get_top_preferences(prefs, "food", limit=3)
    assert len(top) == 3


# ============================================================
# Suggestions
# ============================================================


@pytest.mark.asyncio
async def test_suggest_preferences(engine):
    prefs = UserPreferences(user_id="user1")
    suggestions = engine.suggest_preferences(prefs)
    assert "food" in suggestions
    assert "music" in suggestions
    assert len(suggestions) > 0


@pytest.mark.asyncio
async def test_suggest_with_existing(engine):
    prefs = UserPreferences(
        user_id="user1",
        preferences={"food": ["pizza"]},
    )
    suggestions = engine.suggest_preferences(prefs)
    assert "food" not in suggestions
    assert "music" in suggestions


# ============================================================
# UserPreferences serialization
# ============================================================


def test_preferences_roundtrip():
    prefs = UserPreferences(
        user_id="user1",
        preferences={"food": ["pizza"], "music": ["jazz"]},
        confidence={"food": 0.8, "music": 0.6},
    )
    d = prefs.to_dict()
    restored = UserPreferences.from_dict(d)
    assert restored.user_id == "user1"
    assert restored.preferences == {"food": ["pizza"], "music": ["jazz"]}
    assert restored.confidence["food"] == 0.8
