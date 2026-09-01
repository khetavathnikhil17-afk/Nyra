"""Tests for skills.context module."""

import pytest
from skills.context import SkillContext


def test_defaults():
    ctx = SkillContext()
    assert ctx.user_id == ""
    assert ctx.user_message == ""


def test_construction():
    ctx = SkillContext(
        user_id="user1",
        user_message="hello",
        session_id="sess1",
    )
    assert ctx.user_id == "user1"
    assert ctx.user_message == "hello"


def test_to_dict():
    ctx = SkillContext(user_id="u1", user_message="hi")
    d = ctx.to_dict()
    assert d["user_id"] == "u1"
    assert d["user_message"] == "hi"


def test_from_dict():
    d = {"user_id": "u1", "user_message": "hi", "session_id": "s1"}
    ctx = SkillContext.from_dict(d)
    assert ctx.user_id == "u1"
    assert ctx.session_id == "s1"


def test_from_brain_context():
    class MockTurn:
        role = "user"
        content = "hello"

    class MockEmotionalState:
        mood = "happy"
        intensity = 0.7

    class MockUserProfile:
        name = "Test"
        relationship_days = 30
        intimacy_level = 5

    class MockBrainContext:
        user_id = "u1"
        user_message = "hello"
        conversation_history = [MockTurn()]
        emotional_state = MockEmotionalState()
        user_profile = MockUserProfile()
        memories = []
        tool_outputs = {}

    ctx = SkillContext.from_brain_context(MockBrainContext())
    assert ctx.user_id == "u1"
    assert ctx.emotional_state["mood"] == "happy"
    assert ctx.user_preferences["name"] == "Test"
