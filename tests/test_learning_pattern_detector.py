import pytest
from datetime import datetime, timezone, timedelta
from learning.pattern_detector import InMemoryPatternDetector
from learning.interfaces import (
    Confidence,
    LearningExperience,
    PatternType,
)


@pytest.fixture
def pd():
    return InMemoryPatternDetector()


def _make_experience(**kwargs) -> LearningExperience:
    defaults = {
        "user_id": "u1",
        "conversation_id": "c1",
        "summary": "test",
        "user_sentiment": "neutral",
        "tools_used": [],
        "tools_succeeded": [],
        "tools_failed": [],
        "created_at": datetime.now(timezone.utc),
    }
    defaults.update(kwargs)
    return LearningExperience(**defaults)


@pytest.mark.asyncio
class TestPatternDetection:
    async def test_detect_no_patterns_with_few_experiences(self, pd):
        exps = [_make_experience(summary=f"exp{i}") for i in range(2)]
        patterns = await pd.detect_patterns("u1", exps)
        assert len(patterns) == 0

    async def test_detect_topic_patterns(self, pd):
        exps = [_make_experience(
            summary=f"talk about {t}",
            metadata={"topics": ["python", "coding"]},
        ) for t in range(5)]
        patterns = await pd.detect_patterns("u1", exps)
        topic_patterns = [p for p in patterns if p.pattern_type == PatternType.TOPIC_PREFERENCE]
        assert len(topic_patterns) >= 1

    async def test_detect_tool_patterns(self, pd):
        exps = [_make_experience(
            tools_used=["calculator"],
            tools_succeeded=["calculator"],
        ) for _ in range(5)]
        patterns = await pd.detect_patterns("u1", exps)
        tool_patterns = [p for p in patterns if p.pattern_type == PatternType.TOOL_PREFERENCE]
        assert len(tool_patterns) >= 1

    async def test_detect_temporal_patterns(self, pd):
        morning = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
        exps = [_make_experience(
            created_at=morning + timedelta(hours=i),
            summary=f"morning exp {i}",
        ) for i in range(6)]
        patterns = await pd.detect_patterns("u1", exps)
        time_patterns = [p for p in patterns if p.pattern_type == PatternType.TEMPORAL]
        assert len(time_patterns) >= 1

    async def test_detect_style_patterns(self, pd):
        exps = [_make_experience(user_sentiment="positive") for _ in range(6)]
        patterns = await pd.detect_patterns("u1", exps)
        style_patterns = [p for p in patterns if p.pattern_type == PatternType.CONVERSATION_STYLE]
        assert len(style_patterns) >= 1


@pytest.mark.asyncio
class TestPatternRetrieval:
    async def test_get_active_patterns(self, pd):
        exps = [_make_experience(
            tools_used=["calc"],
            tools_succeeded=["calc"],
            summary=f"t{i}",
        ) for i in range(5)]
        await pd.detect_patterns("u1", exps)
        active = await pd.get_active_patterns("u1")
        assert len(active) >= 1

    async def test_get_active_patterns_by_type(self, pd):
        exps = [_make_experience(
            tools_used=["calc"],
            tools_succeeded=["calc"],
            summary=f"t{i}",
        ) for i in range(5)]
        await pd.detect_patterns("u1", exps)
        tool_patterns = await pd.get_active_patterns("u1", PatternType.TOOL_PREFERENCE)
        assert all(p.pattern_type == PatternType.TOOL_PREFERENCE for p in tool_patterns)


@pytest.mark.asyncio
class TestPatternUpdate:
    async def test_update_pattern(self, pd):
        exps = [_make_experience(
            tools_used=["calc"],
            tools_succeeded=["calc"],
            summary=f"t{i}",
        ) for i in range(5)]
        patterns = await pd.detect_patterns("u1", exps)
        assert len(patterns) >= 1
        result = await pd.update_pattern(patterns[0].id, "new evidence")
        assert result is True

    async def test_update_nonexistent_pattern(self, pd):
        result = await pd.update_pattern("nonexistent", "evidence")
        assert result is False


@pytest.mark.asyncio
class TestPatternStats:
    async def test_user_stats(self, pd):
        exps = [_make_experience(
            tools_used=["calc"],
            tools_succeeded=["calc"],
            summary=f"t{i}",
        ) for i in range(5)]
        await pd.detect_patterns("u1", exps)
        stats = await pd.get_user_stats("u1")
        assert stats["total_patterns"] >= 1
