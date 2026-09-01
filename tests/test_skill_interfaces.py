"""Tests for skills.interfaces module."""

import pytest
from skills.interfaces import (
    ExecutionMode,
    InputType,
    OutputType,
    PermissionLevel,
    RetryPolicy,
    RetryStrategy,
    SkillCategory,
    SkillMetadata,
    SkillOutput,
    SkillParameter,
    SkillStatus,
)


class TestSkillParameter:
    def test_construction(self):
        p = SkillParameter(name="query", type=InputType.STRING, required=True)
        assert p.name == "query"
        assert p.required is True

    def test_defaults(self):
        p = SkillParameter(name="test")
        assert p.type == InputType.STRING
        assert p.required is True

    def test_to_dict(self):
        p = SkillParameter(name="city", type=InputType.STRING, description="City name")
        d = p.to_dict()
        assert d["name"] == "city"
        assert d["type"] == "string"


class TestSkillOutput:
    def test_construction(self):
        o = SkillOutput(name="result", type=OutputType.TEXT)
        assert o.name == "result"

    def test_to_dict(self):
        o = SkillOutput(name="data", type=OutputType.JSON)
        d = o.to_dict()
        assert d["type"] == "json"


class TestRetryPolicy:
    def test_defaults(self):
        p = RetryPolicy()
        assert p.strategy == RetryStrategy.NONE
        assert p.max_retries == 3

    def test_to_dict(self):
        p = RetryPolicy(strategy=RetryStrategy.EXPONENTIAL, max_retries=5)
        d = p.to_dict()
        assert d["strategy"] == "exponential"
        assert d["max_retries"] == 5


class TestSkillMetadata:
    def test_construction(self):
        m = SkillMetadata(
            id="test",
            name="Test",
            description="A test skill",
            category=SkillCategory.UTILITY,
        )
        assert m.id == "test"
        assert m.enabled is True

    def test_to_dict(self):
        m = SkillMetadata(
            id="test",
            name="Test",
            description="A test skill",
            category=SkillCategory.UTILITY,
        )
        d = m.to_dict()
        assert d["id"] == "test"
        assert d["category"] == "utility"
        assert d["enabled"] is True


class TestEnums:
    def test_skill_category(self):
        assert SkillCategory.UTILITY.value == "utility"
        assert SkillCategory.INFORMATION.value == "information"

    def test_permission_level(self):
        assert PermissionLevel.PUBLIC.value == "public"
        assert PermissionLevel.ADMINISTRATOR.value == "administrator"

    def test_skill_status(self):
        assert SkillStatus.ACTIVE.value == "active"
        assert SkillStatus.DISABLED.value == "disabled"

    def test_execution_mode(self):
        assert ExecutionMode.PARALLEL.value == "parallel"

    def test_input_type(self):
        assert InputType.STRING.value == "string"
        assert InputType.JSON.value == "json"

    def test_output_type(self):
        assert OutputType.TEXT.value == "text"
        assert OutputType.FILE.value == "file"

    def test_retry_strategy(self):
        assert RetryStrategy.EXPONENTIAL.value == "exponential"
