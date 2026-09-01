"""Tests for personality.style module."""

import pytest
from personality.style import StyleEngine
from personality.interfaces import (
    PersonalityContext,
    ResponseTexture,
    StyleGuidance,
)


@pytest.fixture
def engine():
    return StyleEngine()


# ============================================================
# Basic style generation
# ============================================================


@pytest.mark.asyncio
async def test_get_style_returns_guidance(engine):
    ctx = PersonalityContext(user_message="hello")
    style = await engine.get_style(ctx)
    assert isinstance(style, StyleGuidance)


@pytest.mark.asyncio
async def test_default_style(engine):
    ctx = PersonalityContext()
    style = await engine.get_style(ctx)
    assert style.sentence_length in ("short", "medium", "long", "varied")
    assert style.pacing in ("fast", "natural", "slow", "deliberate")


# ============================================================
# Preset selection
# ============================================================


@pytest.mark.asyncio
async def test_emotional_support_preset(engine):
    ctx = PersonalityContext(intent="seek_comfort", mood="sad")
    style = await engine.get_style(ctx)
    assert style.pacing == "slow"
    assert style.use_emojis is False


@pytest.mark.asyncio
async def test_playful_preset(engine):
    ctx = PersonalityContext(mood="playful")
    style = await engine.get_style(ctx)
    assert style.pacing in ("fast", "natural", "slow")
    assert style.texture in (ResponseTexture.PLAYFUL, ResponseTexture.BRATTY)


@pytest.mark.asyncio
async def test_serious_preset(engine):
    ctx = PersonalityContext(intent="casual_chat", mood="angry")
    style = await engine.get_style(ctx)
    assert style.tone in ("neutral", "warm", "serious")


@pytest.mark.asyncio
async def test_intimate_preset(engine):
    ctx = PersonalityContext(intent="flirt", intimacy_level=9)
    style = await engine.get_style(ctx)
    assert style.texture in (ResponseTexture.INTIMATE, ResponseTexture.PLAYFUL)


# ============================================================
# Trait modifications
# ============================================================


@pytest.mark.asyncio
async def test_warmth_affects_tone(engine):
    ctx = PersonalityContext()
    style = await engine.get_style(ctx, trait_values={"warmth": 0.9})
    assert style.tone == "warm"


@pytest.mark.asyncio
async def test_humor_affects_emojis(engine):
    ctx = PersonalityContext()
    style = await engine.get_style(
        ctx, trait_values={"humor": 0.8, "playfulness": 0.7},
    )
    assert style.use_emojis is True


@pytest.mark.asyncio
async def test_patience_affects_pacing(engine):
    ctx = PersonalityContext()
    style = await engine.get_style(ctx, trait_values={"patience": 0.9})
    assert style.pacing in ("slow", "natural")


# ============================================================
# Context overrides
# ============================================================


@pytest.mark.asyncio
async def test_high_intensity_softens(engine):
    ctx = PersonalityContext(emotional_intensity=0.9)
    style = await engine.get_style(ctx)
    assert style.pacing == "slow"
    assert style.use_emojis is False


@pytest.mark.asyncio
async def test_abandonment_warms(engine):
    ctx = PersonalityContext(abandonment_stage="worried")
    style = await engine.get_style(ctx)
    assert style.tone == "warm"
    assert style.encouragement_level == "enthusiastic"


# ============================================================
# Preset listing
# ============================================================


def test_list_presets(engine):
    presets = engine.list_presets()
    assert "emotional_support" in presets
    assert "playful_banter" in presets
    assert "casual_chat" in presets


def test_get_preset(engine):
    preset = engine.get_preset("emotional_support")
    assert preset is not None
    assert preset["pacing"] == "slow"


def test_get_preset_unknown(engine):
    preset = engine.get_preset("nonexistent")
    assert preset is None
