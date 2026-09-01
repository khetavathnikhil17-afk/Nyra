import pytest
from learning.adaptive_learning import InMemoryAdaptiveLearner
from learning.interfaces import AdaptationType, Confidence


@pytest.fixture
def al():
    return InMemoryAdaptiveLearner()


@pytest.mark.asyncio
class TestToolResultRecording:
    async def test_record_success(self, al):
        await al.record_tool_result("u1", "calc", True, 100.0)
        rankings = await al.get_tool_rankings("u1")
        assert len(rankings) == 1
        assert rankings[0].success_rate == 1.0

    async def test_record_mixed(self, al):
        await al.record_tool_result("u1", "calc", True, 100.0)
        await al.record_tool_result("u1", "calc", False, 200.0)
        rankings = await al.get_tool_rankings("u1")
        assert rankings[0].success_rate == 0.5

    async def test_record_updates_avg_time(self, al):
        await al.record_tool_result("u1", "calc", True, 100.0)
        await al.record_tool_result("u1", "calc", True, 300.0)
        rankings = await al.get_tool_rankings("u1")
        assert rankings[0].avg_execution_time_ms == 200.0


@pytest.mark.asyncio
class TestToolAdaptation:
    async def test_adapt_tool_selection_ranks_by_success(self, al):
        await al.record_tool_result("u1", "good_tool", True, 100.0)
        await al.record_tool_result("u1", "good_tool", True, 100.0)
        await al.record_tool_result("u1", "bad_tool", False, 100.0)
        ranked = await al.adapt_tool_selection("u1", ["good_tool", "bad_tool"], {})
        assert ranked[0] == "good_tool"

    async def test_adapt_tool_selection_prefers_category_match(self, al):
        ranked = await al.adapt_tool_selection(
            "u1",
            ["weather_api", "calc"],
            {"category": "weather"},
        )
        assert ranked[0] == "weather_api"

    async def test_adapt_tool_selection_empty_tools(self, al):
        ranked = await al.adapt_tool_selection("u1", [], {})
        assert ranked == []


@pytest.mark.asyncio
class TestResponseStyleAdaptation:
    async def test_default_style(self, al):
        style = await al.adapt_response_style("u1", {})
        assert style["detail_level"] == "moderate"
        assert style["tone"] == "friendly"

    async def test_new_user_low_proactiveness(self, al):
        style = await al.adapt_response_style("u1", {"total_interactions": 2})
        assert style["proactiveness"] == "low"

    async def test_experienced_user_high_proactiveness(self, al):
        style = await al.adapt_response_style("u1", {"total_interactions": 100})
        assert style["proactiveness"] == "high"


@pytest.mark.asyncio
class TestAdaptationSuggestion:
    async def test_suggest_adaptation(self, al):
        result = await al.suggest_adaptation(
            "u1", AdaptationType.DETAIL_LEVEL, "More details", "moderate", "high"
        )
        assert result.applied is True
        assert result.after_value == "high"

    async def test_get_adaptations(self, al):
        await al.suggest_adaptation("u1", AdaptationType.TONE_ADJUSTMENT, "t", "casual", "formal")
        adaps = await al.get_adaptations("u1")
        assert len(adaps) == 1


@pytest.mark.asyncio
class TestAdaptiveStats:
    async def test_user_stats(self, al):
        await al.record_tool_result("u1", "calc", True, 100.0)
        await al.suggest_adaptation("u1", AdaptationType.DETAIL_LEVEL, "d", "m", "h")
        stats = await al.get_user_stats("u1")
        assert stats["tools_tracked"] == 1
        assert stats["adaptations_applied"] == 1
