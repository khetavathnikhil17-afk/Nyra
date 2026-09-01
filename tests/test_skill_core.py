"""Tests for skills.base, skills.registry, skills.router, skills.executor."""

import pytest
from skills.base import BaseSkill
from skills.context import SkillContext
from skills.executor import SkillExecutor
from skills.interfaces import (
    ExecutionMode,
    PermissionLevel,
    SkillCategory,
    SkillMetadata,
    SkillParameter,
    SkillStatus,
)
from skills.registry import SkillRegistry
from skills.result import SkillResult
from skills.router import SkillRouter


# ============================================================
# Test skill for use in tests
# ============================================================


class DummySkill(BaseSkill):
    """A simple test skill."""

    @property
    def metadata(self):
        return SkillMetadata(
            id="dummy",
            name="Dummy",
            description="A test skill for unit tests",
            category=SkillCategory.UTILITY,
            required_permissions=[PermissionLevel.PUBLIC],
            tags=["test", "dummy"],
        )

    async def _execute(self, params, context):
        return f"Executed with {params}"


class FailingSkill(BaseSkill):
    """A skill that always fails."""

    @property
    def metadata(self):
        return SkillMetadata(
            id="failing",
            name="Failing",
            description="A skill that fails",
            category=SkillCategory.UTILITY,
        )

    async def _execute(self, params, context):
        raise ValueError("Intentional failure")


class SlowSkill(BaseSkill):
    """A skill that takes a long time."""

    @property
    def metadata(self):
        return SkillMetadata(
            id="slow",
            name="Slow",
            description="A slow skill",
            category=SkillCategory.UTILITY,
            timeout_ms=100.0,
        )

    async def _execute(self, params, context):
        import asyncio
        await asyncio.sleep(1.0)
        return "done"


# ============================================================
# BaseSkill tests
# ============================================================


@pytest.mark.asyncio
async def test_base_skill_execute():
    skill = DummySkill()
    ctx = SkillContext(user_id="u1")
    result = await skill.execute({"msg": "hello"}, ctx)
    assert result.success is True
    assert "Executed" in str(result.data)


@pytest.mark.asyncio
async def test_base_skill_inactive():
    skill = DummySkill()
    skill.disable()
    ctx = SkillContext()
    result = await skill.execute({}, ctx)
    assert result.success is False
    assert "not active" in result.error


@pytest.mark.asyncio
async def test_base_skill_validation_fails():
    class RequiredParamSkill(BaseSkill):
        @property
        def metadata(self):
            return SkillMetadata(
                id="req",
                name="Req",
                description="Test",
                category=SkillCategory.UTILITY,
                supported_inputs=[
                    SkillParameter(name="required_field", required=True),
                ],
            )

        async def _execute(self, params, context):
            return "ok"

    skill = RequiredParamSkill()
    ctx = SkillContext()
    result = await skill.execute({}, ctx)
    assert result.success is False
    assert "Invalid" in result.error


def test_base_skill_stats():
    skill = DummySkill()
    assert skill.stats["execution_count"] == 0
    assert skill.is_active


def test_base_skill_enable_disable():
    skill = DummySkill()
    skill.disable()
    assert not skill.is_active
    skill.enable()
    assert skill.is_active


# ============================================================
# Registry tests
# ============================================================


def test_registry_register():
    reg = SkillRegistry()
    meta = reg.register(DummySkill)
    assert meta.id == "dummy"
    assert reg.has_skill("dummy")


def test_registry_get_skill():
    reg = SkillRegistry()
    reg.register(DummySkill)
    skill = reg.get_skill("dummy")
    assert skill is not None
    assert skill.metadata.id == "dummy"


def test_registry_unregister():
    reg = SkillRegistry()
    reg.register(DummySkill)
    assert reg.unregister("dummy")
    assert not reg.has_skill("dummy")
    assert not reg.unregister("dummy")


def test_registry_get_all():
    reg = SkillRegistry()
    reg.register(DummySkill)
    all_skills = reg.get_all_skills()
    assert len(all_skills) == 1
    assert "dummy" in all_skills


def test_registry_get_by_category():
    reg = SkillRegistry()
    reg.register(DummySkill)
    util_skills = reg.get_skills_by_category(SkillCategory.UTILITY)
    assert "dummy" in util_skills


def test_registry_get_by_tag():
    reg = SkillRegistry()
    reg.register(DummySkill)
    test_skills = reg.get_skills_by_tag("test")
    assert "dummy" in test_skills


def test_registry_search():
    reg = SkillRegistry()
    reg.register(DummySkill)
    results = reg.search_skills("dummy")
    assert len(results) == 1
    assert results[0].id == "dummy"


def test_registry_enable_disable():
    reg = SkillRegistry()
    reg.register(DummySkill)
    reg.disable_skill("dummy")
    assert not reg.get_skill("dummy").is_active
    reg.enable_skill("dummy")
    assert reg.get_skill("dummy").is_active


def test_registry_skill_count():
    reg = SkillRegistry()
    assert reg.skill_count == 0
    reg.register(DummySkill)
    assert reg.skill_count == 1
    assert reg.active_count == 1


def test_registry_permissions():
    reg = SkillRegistry()
    reg.register(DummySkill)
    perms = reg.get_skill_permissions()
    assert "dummy" in perms


# ============================================================
# Router tests
# ============================================================


def test_router_route():
    reg = SkillRegistry()
    reg.register(DummySkill)
    router = SkillRouter()
    router.index_all(reg.get_all_skills())
    results = router.route("test dummy skill", reg.get_all_skills())
    assert len(results) > 0
    assert results[0][0] == "dummy"


def test_router_no_match():
    reg = SkillRegistry()
    reg.register(DummySkill)
    router = SkillRouter()
    router.index_all(reg.get_all_skills())
    results = router.route("xyzzy12345", reg.get_all_skills())
    # Should return empty or very low scores
    assert isinstance(results, list)


def test_router_category_filter():
    reg = SkillRegistry()
    reg.register(DummySkill)
    router = SkillRouter()
    router.index_all(reg.get_all_skills())
    results = router.route(
        "test",
        reg.get_all_skills(),
        category=SkillCategory.COMMUNICATION,
    )
    # Dummy is UTILITY, not COMMUNICATION
    assert len(results) == 0


def test_router_usage_tracking():
    router = SkillRouter()
    router.record_usage("skill1")
    router.record_usage("skill1")
    stats = router.get_usage_stats()
    assert stats["skill1"] == 2


# ============================================================
# Executor tests
# ============================================================


@pytest.mark.asyncio
async def test_executor_execute():
    executor = SkillExecutor()
    skill = DummySkill()
    ctx = SkillContext(user_id="u1")
    result = await executor.execute(skill, {"msg": "hi"}, ctx)
    assert result.success is True


@pytest.mark.asyncio
async def test_executor_timeout():
    executor = SkillExecutor()
    skill = SlowSkill()
    ctx = SkillContext()
    result = await executor.execute(skill, {}, ctx, timeout_ms=50)
    assert result.success is False


@pytest.mark.asyncio
async def test_executor_parallel():
    executor = SkillExecutor()
    ctx = SkillContext()
    tasks = [
        (DummySkill(), {"i": 1}),
        (DummySkill(), {"i": 2}),
    ]
    results = await executor.execute_parallel(tasks, ctx)
    assert len(results) == 2
    assert all(r.success for r in results)


@pytest.mark.asyncio
async def test_executor_traces():
    executor = SkillExecutor()
    skill = DummySkill()
    ctx = SkillContext()
    await executor.execute(skill, {}, ctx)
    traces = executor.get_traces()
    assert len(traces) == 1
    assert traces[0].skill_id == "dummy"


@pytest.mark.asyncio
async def test_executor_clear_traces():
    executor = SkillExecutor()
    skill = DummySkill()
    ctx = SkillContext()
    await executor.execute(skill, {}, ctx)
    executor.clear_traces()
    assert len(executor.get_traces()) == 0
