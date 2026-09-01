"""Tests for personality.interfaces module."""

import pytest
from personality.interfaces import (
    AdaptationProfile,
    BehaviorGuidance,
    BoundaryRule,
    BoundaryType,
    CuriosityTrigger,
    HumorStyle,
    PersonalityContext,
    PersonalitySnapshot,
    ResponseTexture,
    StyleGuidance,
    TraitValue,
)


# ============================================================
# TraitValue
# ============================================================


class TestTraitValue:
    def test_construction(self):
        t = TraitValue(name="warmth", value=0.8, baseline=0.7)
        assert t.name == "warmth"
        assert t.value == 0.8
        assert t.baseline == 0.7

    def test_effective_no_drift(self):
        t = TraitValue(name="test", value=0.8, baseline=0.8, drift_resistance=1.0)
        assert t.effective == 0.8

    def test_effective_with_drift(self):
        t = TraitValue(name="test", value=0.9, baseline=0.5, drift_resistance=0.5)
        effective = t.effective
        assert effective == 0.7  # 0.5 + (0.9-0.5)*0.5

    def test_adapt_bounded(self):
        t = TraitValue(name="test", value=0.5, baseline=0.5, drift_resistance=0.9)
        t.adapt(0.5, max_drift=0.2)
        assert t.value == 0.7  # 0.5 + 0.2 (capped)

    def test_adapt_negative(self):
        t = TraitValue(name="test", value=0.5, baseline=0.5, drift_resistance=0.9)
        t.adapt(-0.5, max_drift=0.2)
        assert t.value == 0.3  # 0.5 - 0.2 (capped)

    def test_adapt_clamps_to_bounds(self):
        t = TraitValue(name="test", value=0.1, baseline=0.1)
        t.adapt(-0.5)
        assert t.value == 0.0

        t2 = TraitValue(name="test", value=0.9, baseline=0.9)
        t2.adapt(0.5)
        assert t2.value == 1.0


# ============================================================
# StyleGuidance
# ============================================================


class TestStyleGuidance:
    def test_defaults(self):
        s = StyleGuidance()
        assert s.sentence_length == "medium"
        assert s.pacing == "natural"
        assert s.tone == "warm"
        assert s.texture == ResponseTexture.NORMAL

    def test_to_dict(self):
        s = StyleGuidance(tone="playful", use_emojis=False)
        d = s.to_dict()
        assert d["tone"] == "playful"
        assert d["use_emojis"] is False
        assert d["texture"] == "normal"


# ============================================================
# BehaviorGuidance
# ============================================================


class TestBehaviorGuidance:
    def test_defaults(self):
        b = BehaviorGuidance()
        assert b.emotional_approach == "empathetic"
        assert b.depth_level == "moderate"
        assert b.should_ask_followup is False
        assert b.should_use_humor is True

    def test_to_dict(self):
        b = BehaviorGuidance(
            humor_style=HumorStyle.PLAYFUL,
            endearment_level="moderate",
        )
        d = b.to_dict()
        assert d["humor_style"] == "playful"
        assert d["endearment_level"] == "moderate"


# ============================================================
# PersonalityContext
# ============================================================


class TestPersonalityContext:
    def test_defaults(self):
        ctx = PersonalityContext()
        assert ctx.user_message == ""
        assert ctx.mood == "comfortable_quiet"
        assert ctx.emotional_intensity == 0.5
        assert ctx.intent == "casual_chat"

    def test_custom(self):
        ctx = PersonalityContext(
            mood="sad",
            emotional_intensity=0.9,
            intent="seek_comfort",
        )
        assert ctx.mood == "sad"
        assert ctx.emotional_intensity == 0.9


# ============================================================
# BoundaryRule
# ============================================================


class TestBoundaryRule:
    def test_construction(self):
        r = BoundaryRule(
            id="test",
            boundary_type=BoundaryType.CONTENT,
            description="Test rule",
            condition="Always",
            action="block",
        )
        assert r.id == "test"
        assert r.active is True

    def test_to_dict(self):
        r = BoundaryRule(
            id="test",
            boundary_type=BoundaryType.EMOTIONAL,
            description="Test",
            condition="When sad",
            action="modify",
            severity=0.7,
        )
        d = r.to_dict()
        assert d["boundary_type"] == "emotional"
        assert d["severity"] == 0.7


# ============================================================
# AdaptationProfile
# ============================================================


class TestAdaptationProfile:
    def test_defaults(self):
        p = AdaptationProfile(user_id="user1")
        assert p.user_id == "user1"
        assert p.humor_adjustment == 0.0
        assert p.adaptation_rate == 0.05

    def test_to_dict_roundtrip(self):
        p = AdaptationProfile(
            user_id="user1",
            humor_adjustment=0.1,
            depth_adjustment=-0.05,
        )
        d = p.to_dict()
        restored = AdaptationProfile.from_dict(d)
        assert restored.user_id == "user1"
        assert restored.humor_adjustment == 0.1


# ============================================================
# Enums
# ============================================================


class TestEnums:
    def test_humor_style_values(self):
        assert HumorStyle.WITTY.value == "witty"
        assert HumorStyle.PLAYFUL.value == "playful"
        assert HumorStyle.NONE.value == "none"

    def test_curiosity_trigger_values(self):
        assert CuriosityTrigger.FOLLOW_UP.value == "follow_up"
        assert CuriosityTrigger.NONE.value == "none"

    def test_response_texture_values(self):
        assert ResponseTexture.NORMAL.value == "normal"
        assert ResponseTexture.VULNERABLE.value == "vulnerable"

    def test_boundary_type_values(self):
        assert BoundaryType.CONTENT.value == "content"
        assert BoundaryType.CRISIS.value == "crisis" if hasattr(BoundaryType, "CRISIS") else True


# ============================================================
# PersonalitySnapshot
# ============================================================


class TestPersonalitySnapshot:
    def test_construction(self):
        snap = PersonalitySnapshot(
            traits={"warmth": 0.8},
            humor_style=HumorStyle.WITTY,
        )
        assert snap.traits["warmth"] == 0.8
        assert snap.humor_style == HumorStyle.WITTY
