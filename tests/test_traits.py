"""Tests for personality.traits module."""

import pytest
from personality.traits import TraitManager, DEFAULT_TRAITS


@pytest.fixture
def manager():
    return TraitManager()


# ============================================================
# Basic trait operations
# ============================================================


def test_get_default_trait(manager):
    value = manager.get("warmth")
    assert 0.0 <= value <= 1.0
    assert value == DEFAULT_TRAITS["warmth"]["value"]


def test_get_unknown_trait(manager):
    value = manager.get("nonexistent")
    assert value == 0.5


def test_set_trait(manager):
    manager.set("warmth", 0.9)
    assert manager.get_raw("warmth") == 0.9


def test_set_trait_clamps(manager):
    manager.set("warmth", 1.5)
    assert manager.get_raw("warmth") == 1.0
    manager.set("warmth", -0.5)
    assert manager.get_raw("warmth") == 0.0


def test_get_baseline(manager):
    baseline = manager.get_baseline("warmth")
    assert baseline == DEFAULT_TRAITS["warmth"]["baseline"]


def test_get_raw(manager):
    raw = manager.get_raw("warmth")
    assert raw == DEFAULT_TRAITS["warmth"]["value"]


# ============================================================
# Adaptation
# ============================================================


def test_adapt_within_bounds(manager):
    original = manager.get_raw("warmth")
    manager.adapt("warmth", 0.1)
    assert manager.get_raw("warmth") > original


def test_adapt_bounded_drift(manager):
    original_baseline = manager.get_baseline("warmth")
    manager.adapt("warmth", 0.5, max_drift=0.1)
    drift = abs(manager.get_raw("warmth") - original_baseline)
    assert drift <= 0.1 + 1e-9


def test_adapt_negative(manager):
    original_baseline = manager.get_baseline("warmth")
    manager.adapt("warmth", -0.5, max_drift=0.1)
    drift = abs(manager.get_raw("warmth") - original_baseline)
    assert drift <= 0.1 + 1e-9


# ============================================================
# Trait interactions
# ============================================================


def test_trait_interactions(manager):
    manager.set("warmth", 0.9)
    old_empathy = manager.get_raw("empathy")
    manager._apply_interactions("warmth")
    # Warmth boosts empathy
    assert manager.get_raw("empathy") >= old_empathy


# ============================================================
# Get all
# ============================================================


def test_get_all(manager):
    all_traits = manager.get_all()
    assert "warmth" in all_traits
    assert "empathy" in all_traits
    assert len(all_traits) == len(DEFAULT_TRAITS)


def test_get_all_raw(manager):
    all_raw = manager.get_all_raw()
    assert len(all_raw) == len(DEFAULT_TRAITS)


# ============================================================
# Serialization
# ============================================================


def test_to_dict(manager):
    d = manager.to_dict()
    assert "warmth" in d
    assert "value" in d["warmth"]


def test_from_dict(manager):
    d = manager.to_dict()
    restored = TraitManager.from_dict(d)
    assert restored.get("warmth") == manager.get("warmth")


def test_from_dict_empty():
    m = TraitManager.from_dict({})
    assert len(m.get_all()) == 10


# ============================================================
# Context modifications
# ============================================================


def test_modify_for_sad_context(manager):
    mods = manager.modify_for_context("sad", 0.8, 0)
    assert mods.get("warmth", 0) > 0
    assert mods.get("empathy", 0) > 0
    assert mods.get("playfulness", 0) < 0


def test_modify_for_happy_context(manager):
    mods = manager.modify_for_context("happy", 0.7, 0)
    assert mods.get("playfulness", 0) > 0
    assert mods.get("humor", 0) > 0


def test_modify_for_relationship(manager):
    mods = manager.modify_for_context("neutral", 0.5, 100)
    assert mods.get("warmth", 0) > 0


def test_modify_empty(manager):
    mods = manager.modify_for_context("neutral", 0.5, 0)
    assert isinstance(mods, dict)
