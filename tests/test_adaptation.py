"""Tests for personality.adaptation module."""

import pytest
from personality.adaptation import AdaptationEngine
from personality.interfaces import AdaptationProfile


@pytest.fixture
def engine():
    return AdaptationEngine()


# ============================================================
# Profile management
# ============================================================


def test_get_profile_creates(engine):
    profile = engine.get_profile("user1")
    assert isinstance(profile, AdaptationProfile)
    assert profile.user_id == "user1"


def test_get_profile_caches(engine):
    p1 = engine.get_profile("user1")
    p2 = engine.get_profile("user1")
    assert p1 is p2


def test_get_profile_different_users(engine):
    p1 = engine.get_profile("user1")
    p2 = engine.get_profile("user2")
    assert p1 is not p2


# ============================================================
# Interaction recording
# ============================================================


@pytest.mark.asyncio
async def test_record_interaction(engine):
    profile = await engine.record_interaction(
        "user1", "I love this conversation",
    )
    assert profile.total_interactions == 1


@pytest.mark.asyncio
async def test_record_increments_count(engine):
    await engine.record_interaction("user1", "hello")
    await engine.record_interaction("user1", "how are you")
    profile = engine.get_profile("user1")
    assert profile.total_interactions == 2


@pytest.mark.asyncio
async def test_adaptation_rate_increases(engine):
    await engine.record_interaction("user1", "hello")
    await engine.record_interaction("user1", "hello")
    profile = engine.get_profile("user1")
    assert profile.adaptation_rate > 0.05


# ============================================================
# Style offsets
# ============================================================


@pytest.mark.asyncio
async def test_humor_adaptation(engine):
    await engine.record_interaction("user1", "lol that was hilarious")
    offsets = engine.get_style_offsets("user1")
    assert isinstance(offsets, dict)


def test_humor_adjustment_default(engine):
    adj = engine.get_humor_adjustment("user1")
    assert adj == 0.0


# ============================================================
# Serialization
# ============================================================


def test_to_dict(engine):
    d = engine.to_dict("user1")
    assert d["user_id"] == "user1"


def test_from_dict(engine):
    engine.from_dict({"user_id": "test", "humor_adjustment": 0.1})
    profile = engine.get_profile("test")
    assert profile.humor_adjustment == 0.1
