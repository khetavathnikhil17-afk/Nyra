"""Tests for personality.humor module."""

import pytest
from personality.humor import HumorEngine
from personality.interfaces import (
    HumorStyle,
    PersonalityContext,
)


@pytest.fixture
def engine():
    return HumorEngine()


@pytest.mark.asyncio
async def test_get_humor_style_returns_enum(engine):
    ctx = PersonalityContext(mood="playful", emotional_intensity=0.3)
    result = await engine.get_humor_style(
        context=ctx,
        trait_humor=0.7,
    )
    assert isinstance(result, HumorStyle)


@pytest.mark.asyncio
async def test_humor_none_when_sad_intense(engine):
    ctx = PersonalityContext(
        mood="sad",
        emotional_intensity=0.9,
        intent="seek_comfort",
    )
    result = await engine.get_humor_style(
        context=ctx,
        trait_humor=0.8,
    )
    assert result == HumorStyle.NONE


@pytest.mark.asyncio
async def test_humor_allowed_playful(engine):
    ctx = PersonalityContext(
        mood="playful",
        emotional_intensity=0.2,
    )
    result = await engine.get_humor_style(
        context=ctx,
        trait_humor=0.7,
    )
    assert result != HumorStyle.NONE


@pytest.mark.asyncio
async def test_humor_allowed_neutral(engine):
    ctx = PersonalityContext(
        mood="neutral",
        emotional_intensity=0.1,
    )
    result = await engine.get_humor_style(
        context=ctx,
        trait_humor=0.6,
    )
    assert result != HumorStyle.NONE


@pytest.mark.asyncio
async def test_humor_flirt(engine):
    ctx = PersonalityContext(
        mood="flirty",
        intent="flirt",
        emotional_intensity=0.3,
    )
    result = await engine.get_humor_style(
        context=ctx,
        trait_humor=0.7,
    )
    assert result != HumorStyle.NONE


def test_get_style_for_mood_playful(engine):
    style = engine.get_style_for_mood("playful")
    assert style == HumorStyle.PLAYFUL


def test_get_style_for_mood_happy(engine):
    style = engine.get_style_for_mood("happy")
    assert style == HumorStyle.WITTY


def test_get_style_for_mood_flirty(engine):
    style = engine.get_style_for_mood("flirty")
    assert style == HumorStyle.TEASING


def test_get_style_for_mood_sad(engine):
    style = engine.get_style_for_mood("sad")
    assert style == HumorStyle.SWEET


def test_get_style_for_mood_neutral(engine):
    style = engine.get_style_for_mood("neutral")
    assert style is None


def test_list_styles(engine):
    styles = engine.list_styles()
    assert "witty" in styles
    assert "playful" in styles
    assert len(styles) == 7  # all except NONE


def test_get_humor_guidance(engine):
    guidance = engine.get_humor_guidance(HumorStyle.WITTY)
    assert "description" in guidance
    assert "tone" in guidance


def test_humor_descriptions_complete(engine):
    for style in HumorStyle:
        if style == HumorStyle.NONE:
            continue
        guidance = engine.get_humor_guidance(style)
        assert len(guidance) > 0
