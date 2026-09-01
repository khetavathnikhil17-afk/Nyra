"""Tests for skills.result module."""

import pytest
from skills.result import (
    SkillError,
    SkillPermissionError,
    SkillResult,
    SkillTimeoutError,
    SkillValidationError,
)


class TestSkillResult:
    def test_ok(self):
        r = SkillResult.ok("hello")
        assert r.success is True
        assert r.data == "hello"

    def test_ok_with_citations(self):
        r = SkillResult.ok("data", citations=["source1"])
        assert r.citations == ["source1"]

    def test_fail(self):
        r = SkillResult.fail("error message", error_code="ERR")
        assert r.success is False
        assert r.error == "error message"
        assert r.error_code == "ERR"

    def test_partial(self):
        r = SkillResult.partial("some data", "partial error")
        assert r.success is True
        assert r.data == "some data"
        assert r.error == "partial error"

    def test_to_dict_success(self):
        r = SkillResult.ok("hello")
        d = r.to_dict()
        assert d["success"] is True
        assert d["data"] == "hello"

    def test_to_dict_failure(self):
        r = SkillResult.fail("error")
        d = r.to_dict()
        assert d["success"] is False
        assert d["error"] == "error"

    def test_to_text_string(self):
        r = SkillResult.ok("hello world")
        assert r.to_text() == "hello world"

    def test_to_text_dict(self):
        r = SkillResult.ok({"temp": "72°F", "city": "NYC"})
        text = r.to_text()
        assert "temp" in text
        assert "72°F" in text

    def test_to_text_error(self):
        r = SkillResult.fail("something broke")
        assert r.to_text() == "Error: something broke"


class TestSkillErrors:
    def test_skill_error(self):
        e = SkillError("test error", skill_id="weather")
        assert str(e) == "test error"
        assert e.skill_id == "weather"

    def test_timeout_error(self):
        e = SkillTimeoutError("timed out", skill_id="search")
        assert e.skill_id == "search"

    def test_permission_error(self):
        e = SkillPermissionError("no access")
        assert str(e) == "no access"

    def test_validation_error(self):
        e = SkillValidationError("bad input", error_code="VALIDATION")
        assert e.error_code == "VALIDATION"
