"""Tests for built-in skill wrappers."""

import pytest
from skills.builtin.calculator_skill import CalculatorSkill
from skills.builtin.weather_skill import WeatherSkill
from skills.builtin.web_search_skill import WebSearchSkill
from skills.builtin.email_skill import EmailSkill
from skills.builtin.news_skill import NewsSkill
from skills.builtin.terminal_skill import TerminalSkill
from skills.context import SkillContext
from skills.interfaces import PermissionLevel
from skills.registry import SkillRegistry


@pytest.fixture
def ctx():
    return SkillContext(user_id="test_user")


# ============================================================
# Weather Skill
# ============================================================


def test_weather_metadata():
    skill = WeatherSkill()
    meta = skill.metadata
    assert meta.id == "weather"
    assert meta.required_permissions == [PermissionLevel.PUBLIC]
    assert any(p.name == "city" for p in meta.supported_inputs)


@pytest.mark.asyncio
async def test_weather_validate_params():
    skill = WeatherSkill()
    assert await skill.validate_params({"city": "Paris"})
    assert not await skill.validate_params({})
    assert not await skill.validate_params({"city": ""})


# ============================================================
# Web Search Skill
# ============================================================


def test_web_search_metadata():
    skill = WebSearchSkill()
    meta = skill.metadata
    assert meta.id == "web_search"
    assert "search" in meta.tags


@pytest.mark.asyncio
async def test_web_search_validate_params():
    skill = WebSearchSkill()
    assert await skill.validate_params({"query": "python tutorial"})
    assert not await skill.validate_params({})
    assert not await skill.validate_params({"query": ""})


# ============================================================
# Email Skill
# ============================================================


def test_email_metadata():
    skill = EmailSkill()
    meta = skill.metadata
    assert meta.id == "email"
    assert "authenticated" in [p.value for p in meta.required_permissions]


@pytest.mark.asyncio
async def test_email_validate_params():
    skill = EmailSkill()
    assert await skill.validate_params({
        "to_email": "test@example.com",
        "subject": "Hello",
        "message": "World",
    })
    assert not await skill.validate_params({
        "to_email": "not-an-email",
        "subject": "Hi",
        "message": "There",
    })
    assert not await skill.validate_params({
        "to_email": "test@example.com",
        "subject": "",
        "message": "Hi",
    })


@pytest.mark.asyncio
async def test_email_health_check():
    skill = EmailSkill()
    # Without env vars, health check should fail
    result = await skill.health_check()
    # Just check it returns a bool without crashing
    assert isinstance(result, bool)


# ============================================================
# Calculator Skill
# ============================================================


def test_calculator_metadata():
    skill = CalculatorSkill()
    meta = skill.metadata
    assert meta.id == "calculator"
    assert meta.category.value == "utility"


@pytest.mark.asyncio
async def test_calculator_validate_params():
    skill = CalculatorSkill()
    assert await skill.validate_params({"expression": "2 + 2"})
    assert not await skill.validate_params({})
    assert not await skill.validate_params({"expression": ""})


# ============================================================
# News Skill
# ============================================================


def test_news_metadata():
    skill = NewsSkill()
    meta = skill.metadata
    assert meta.id == "news"
    assert "news" in meta.tags


@pytest.mark.asyncio
async def test_news_validate_params():
    skill = NewsSkill()
    assert await skill.validate_params({"topic": "technology"})
    assert await skill.validate_params({})  # topic has default


# ============================================================
# Terminal Skill
# ============================================================


def test_terminal_metadata():
    skill = TerminalSkill()
    meta = skill.metadata
    assert meta.id == "terminal"
    assert "owner_only" in [p.value for p in meta.required_permissions]


@pytest.mark.asyncio
async def test_terminal_validate_params():
    skill = TerminalSkill()
    assert await skill.validate_params({"command": "echo hello"})
    assert not await skill.validate_params({})
    assert not await skill.validate_params({"command": ""})
    # Dangerous command
    assert not await skill.validate_params({"command": "rm -rf /"})


# ============================================================
# Registry integration
# ============================================================


def test_register_builtin_skills():
    reg = SkillRegistry()
    reg.register(WeatherSkill)
    reg.register(WebSearchSkill)
    reg.register(EmailSkill)
    reg.register(CalculatorSkill)
    reg.register(NewsSkill)
    reg.register(TerminalSkill)
    assert reg.skill_count == 6
    assert reg.has_skill("weather")
    assert reg.has_skill("web_search")
    assert reg.has_skill("email")
    assert reg.has_skill("calculator")
    assert reg.has_skill("news")
    assert reg.has_skill("terminal")


def test_builtin_skill_categories():
    reg = SkillRegistry()
    reg.register(WeatherSkill)
    reg.register(WebSearchSkill)
    reg.register(EmailSkill)
    reg.register(CalculatorSkill)
    reg.register(NewsSkill)
    reg.register(TerminalSkill)

    util = reg.get_skills_by_category(
        __import__("skills.interfaces", fromlist=["SkillCategory"]).SkillCategory.UTILITY,
    )
    assert "weather" in util
    assert "calculator" in util

    info = reg.get_skills_by_category(
        __import__("skills.interfaces", fromlist=["SkillCategory"]).SkillCategory.INFORMATION,
    )
    assert "web_search" in info
    assert "news" in info

    comm = reg.get_skills_by_category(
        __import__("skills.interfaces", fromlist=["SkillCategory"]).SkillCategory.COMMUNICATION,
    )
    assert "email" in comm
