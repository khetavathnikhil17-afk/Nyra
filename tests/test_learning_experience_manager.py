import pytest
from learning.experience_manager import InMemoryExperienceManager
from learning.interfaces import LearningExperience


@pytest.fixture
def em():
    return InMemoryExperienceManager()


@pytest.mark.asyncio
class TestExperienceRecording:
    async def test_record_experience(self, em):
        exp = LearningExperience(
            user_id="u1",
            conversation_id="c1",
            summary="Helped with Python",
            tools_used=["calculator", "web_search"],
            tools_succeeded=["calculator"],
            tools_failed=["web_search"],
            user_sentiment="positive",
        )
        eid = await em.record_experience(exp)
        assert eid == exp.id

    async def test_record_multiple_experiences(self, em):
        for i in range(5):
            exp = LearningExperience(user_id="u1", conversation_id=f"c{i}", summary=f"Exp {i}")
            await em.record_experience(exp)
        stats = await em.get_user_stats("u1")
        assert stats["total_experiences"] == 5


@pytest.mark.asyncio
class TestSuccessfulPatterns:
    async def test_get_successful_patterns(self, em):
        for i in range(3):
            exp = LearningExperience(
                user_id="u1",
                conversation_id=f"c{i}",
                summary=f"Success {i}",
                user_sentiment="positive",
                tools_succeeded=["tool1"],
            )
            await em.record_experience(exp)
        patterns = await em.get_successful_patterns("u1")
        assert len(patterns) == 3

    async def test_excludes_failed_experiences(self, em):
        await em.record_experience(LearningExperience(
            user_id="u1", conversation_id="c1", summary="fail",
            user_sentiment="negative", tools_failed=["tool1"],
        ))
        patterns = await em.get_successful_patterns("u1")
        assert len(patterns) == 0


@pytest.mark.asyncio
class TestToolPerformance:
    async def test_tool_performance_tracking(self, em):
        exp = LearningExperience(
            user_id="u1", conversation_id="c1", summary="test",
            tools_used=["calc"], tools_succeeded=["calc"],
        )
        await em.record_experience(exp)
        perf = await em.get_tool_performance("u1", "calc")
        assert perf is not None
        assert perf.success_count == 1
        assert perf.total_count == 1

    async def test_tool_performance_mixed(self, em):
        await em.record_experience(LearningExperience(
            user_id="u1", conversation_id="c1", summary="s",
            tools_used=["calc"], tools_succeeded=["calc"],
        ))
        await em.record_experience(LearningExperience(
            user_id="u1", conversation_id="c2", summary="f",
            tools_used=["calc"], tools_failed=["calc"],
        ))
        perf = await em.get_tool_performance("u1", "calc")
        assert perf.success_rate == 0.5

    async def test_get_all_tool_performance(self, em):
        for tool in ["calc", "search", "email"]:
            await em.record_experience(LearningExperience(
                user_id="u1", conversation_id="c1", summary="t",
                tools_used=[tool], tools_succeeded=[tool],
            ))
        all_perf = await em.get_all_tool_performance("u1")
        assert len(all_perf) == 3


@pytest.mark.asyncio
class TestExperienceStats:
    async def test_user_stats(self, em):
        await em.record_experience(LearningExperience(
            user_id="u1", conversation_id="c1", summary="pos",
            user_sentiment="positive", tools_used=["t1"], tools_succeeded=["t1"],
        ))
        await em.record_experience(LearningExperience(
            user_id="u1", conversation_id="c2", summary="neg",
            user_sentiment="negative", tools_used=["t2"], tools_failed=["t2"],
        ))
        stats = await em.get_user_stats("u1")
        assert stats["total_experiences"] == 2
        assert stats["successful_experiences"] == 1
        assert stats["success_rate"] == 0.5
