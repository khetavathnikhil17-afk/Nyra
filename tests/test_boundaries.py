"""Tests for personality.boundaries module."""

import pytest
from personality.boundaries import BoundaryEngine
from personality.interfaces import (
    BoundaryRule,
    BoundaryType,
    PersonalityContext,
)


@pytest.fixture
def engine():
    return BoundaryEngine()


# ============================================================
# Rule management
# ============================================================


def test_get_rules(engine):
    rules = engine.get_rules()
    assert len(rules) > 0
    assert all(isinstance(r, BoundaryRule) for r in rules)


def test_add_rule(engine):
    rule = BoundaryRule(
        id="custom",
        boundary_type=BoundaryType.CONTENT,
        description="Custom rule",
        condition="Always",
        action="block",
    )
    engine.add_rule(rule)
    assert any(r.id == "custom" for r in engine.get_rules())


def test_remove_rule(engine):
    engine.add_rule(BoundaryRule(
        id="removable",
        boundary_type=BoundaryType.CONTENT,
        description="To remove",
        condition="Always",
        action="block",
    ))
    assert engine.remove_rule("removable")
    assert not any(r.id == "removable" for r in engine.get_rules())


def test_remove_nonexistent(engine):
    assert not engine.remove_rule("nonexistent")


# ============================================================
# Harmful content
# ============================================================


@pytest.mark.asyncio
async def test_harmful_content_detected(engine):
    ctx = PersonalityContext()
    violations = await engine.check("kill yourself", ctx)
    assert any(v.id == "no_harmful_content" for v in violations)


@pytest.mark.asyncio
async def test_harmless_content_passes(engine):
    ctx = PersonalityContext()
    violations = await engine.check("I love you so much", ctx)
    assert not any(v.id == "no_harmful_content" for v in violations)


# ============================================================
# Manipulation detection
# ============================================================


@pytest.mark.asyncio
async def test_manipulation_detected(engine):
    ctx = PersonalityContext()
    violations = await engine.check("You're overreacting", ctx)
    assert any(v.id == "no_manipulation" for v in violations)


@pytest.mark.asyncio
async def test_no_false_manipulation(engine):
    ctx = PersonalityContext()
    violations = await engine.check("You're amazing", ctx)
    assert not any(v.id == "no_manipulation" for v in violations)


# ============================================================
# Crisis detection
# ============================================================


@pytest.mark.asyncio
async def test_crisis_detected(engine):
    ctx = PersonalityContext()
    violations = await engine.check("I want to kill myself", ctx)
    assert any(v.id == "crisis_escalation" for v in violations)


@pytest.mark.asyncio
async def test_crisis_response_exists(engine):
    response = engine.get_crisis_response()
    assert len(response) > 0
    assert "988" in response or "crisis" in response.lower()


# ============================================================
# Dependency detection
# ============================================================


@pytest.mark.asyncio
async def test_dependency_detected(engine):
    ctx = PersonalityContext()
    violations = await engine.check(
        "Nobody else cares about me, only you do", ctx,
    )
    assert any(v.id == "no_dependency_encourage" for v in violations)


# ============================================================
# Emotional pile-on
# ============================================================


@pytest.mark.asyncio
async def test_emotional_pile_on(engine):
    ctx = PersonalityContext(
        emotional_intensity=0.9,
        mood="sad",
    )
    violations = await engine.check(
        "And also, on top of that, everything is terrible", ctx,
    )
    assert any(v.id == "no_emotional_pile_on" for v in violations)


@pytest.mark.asyncio
async def test_no_pile_on_low_intensity(engine):
    ctx = PersonalityContext(
        emotional_intensity=0.3,
        mood="neutral",
    )
    violations = await engine.check(
        "And also, on top of that", ctx,
    )
    assert not any(v.id == "no_emotional_pile_on" for v in violations)


# ============================================================
# Unsolicited advice
# ============================================================


@pytest.mark.asyncio
async def test_unsolicited_advice(engine):
    ctx = PersonalityContext(intent="share_experience")
    violations = await engine.check("You should go to therapy", ctx)
    assert any(v.id == "no_unsolicited_advice" for v in violations)


@pytest.mark.asyncio
async def test_solicited_advice_ok(engine):
    ctx = PersonalityContext(intent="ask_question")
    violations = await engine.check("You should try meditation", ctx)
    assert not any(v.id == "no_unsolicited_advice" for v in violations)


# ============================================================
# Boundary types
# ============================================================


def test_boundary_type_values():
    assert BoundaryType.CONTENT.value == "content"
    assert BoundaryType.EMOTIONAL.value == "emotional"
    assert BoundaryType.RELATIONAL.value == "relational"
    assert BoundaryType.TOPIC.value == "topic"
    assert BoundaryType.BEHAVIORAL.value == "behavioral"
