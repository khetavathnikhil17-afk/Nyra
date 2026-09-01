import pytest
from learning.learning_engine import LearningEngine
from learning.interfaces import (
    Confidence,
    FeedbackRecord,
    FeedbackType,
    LearningSource,
    PatternType,
)


@pytest.fixture
def engine():
    return LearningEngine()


@pytest.mark.asyncio
class TestLearningEngineInit:
    async def test_initialize(self, engine):
        await engine.initialize()

    async def test_shutdown(self, engine):
        await engine.shutdown()

    async def test_properties_accessible(self, engine):
        assert engine.knowledge_graph is not None
        assert engine.fact_validator is not None
        assert engine.experience_manager is not None
        assert engine.feedback_processor is not None
        assert engine.pattern_detector is not None
        assert engine.preference_tracker is not None
        assert engine.adaptive_learner is not None


@pytest.mark.asyncio
class TestRecordExperience:
    async def test_record_experience(self, engine):
        eid = await engine.record_experience(
            user_id="u1",
            conversation_id="c1",
            summary="Test conversation",
            tools_used=["calc"],
            tools_succeeded=["calc"],
            user_sentiment="positive",
        )
        assert eid is not None

    async def test_record_experience_increments_state(self, engine):
        await engine.record_experience("u1", "c1", "test")
        state = engine._get_state("u1")
        assert state.total_experiences_recorded == 1


@pytest.mark.asyncio
class TestLearnFromExperience:
    async def test_learn_from_experience_no_experiences(self, engine):
        result = await engine.learn_from_experience("u1")
        assert result.patterns_detected == 0

    async def test_learn_from_experience_with_experiences(self, engine):
        for i in range(5):
            await engine.record_experience(
                "u1", f"c{i}", f"exp{i}",
                tools_used=["calc"],
                tools_succeeded=["calc"],
                user_sentiment="positive",
            )
        result = await engine.learn_from_experience("u1")
        assert result.patterns_detected >= 0


@pytest.mark.asyncio
class TestProcessFeedback:
    async def test_process_correction(self, engine):
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.CORRECTION,
            corrected_value="corrected fact",
            target_type="fact",
            target_id="original",
            original_value="old fact",
        )
        result = await engine.process_feedback(fb)
        assert result.feedback_processed == 1
        assert result.facts_learned == 1

    async def test_process_confirmation(self, engine):
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.CONFIRMATION,
            content="yes that's right",
        )
        result = await engine.process_feedback(fb)
        assert result.feedback_processed == 1


@pytest.mark.asyncio
class TestLearnFact:
    async def test_learn_fact(self, engine):
        result = await engine.learn_fact("u1", "User likes Python")
        assert result.facts_learned == 1

    async def test_learn_fact_with_type(self, engine):
        from learning.interfaces import KnowledgeType
        result = await engine.learn_fact(
            "u1", "User prefers dark mode",
            knowledge_type=KnowledgeType.PREFERENCE,
        )
        assert result.facts_learned == 1


@pytest.mark.asyncio
class TestGetKnowledgeContext:
    async def test_get_knowledge_context(self, engine):
        await engine.learn_fact("u1", "User likes Python programming")
        ctx = await engine.get_knowledge_context("u1", "python")
        assert ctx["total_facts"] >= 1

    async def test_get_knowledge_context_empty(self, engine):
        ctx = await engine.get_knowledge_context("u1", "anything")
        assert ctx["total_facts"] == 0


@pytest.mark.asyncio
class TestLearningProfile:
    async def test_get_learning_profile(self, engine):
        await engine.record_experience("u1", "c1", "test")
        await engine.learn_fact("u1", "fact1")
        profile = await engine.get_learning_profile("u1")
        assert profile["user_id"] == "u1"
        assert profile["state"]["total_experiences_recorded"] == 1
        assert profile["state"]["total_facts_learned"] == 1


@pytest.mark.asyncio
class TestAdaptForContext:
    async def test_adapt_for_context(self, engine):
        await engine.record_tool_usage("u1", "calc", True, 100.0)
        result = await engine.adapt_for_context("u1", ["calc", "search"], {})
        assert "tool_rankings" in result
        assert "response_style" in result
        assert result["tool_rankings"][0] == "calc"


@pytest.mark.asyncio
class TestToolUsage:
    async def test_record_tool_usage(self, engine):
        await engine.record_tool_usage("u1", "calc", True, 150.0)
        rankings = await engine.get_tool_rankings("u1")
        assert len(rankings) == 1
        assert rankings[0]["tool_name"] == "calc"
        assert rankings[0]["success_rate"] == 1.0


@pytest.mark.asyncio
class TestPatterns:
    async def test_get_patterns_empty(self, engine):
        patterns = await engine.get_patterns("u1")
        assert patterns == []


@pytest.mark.asyncio
class TestPreferences:
    async def test_learn_and_get_preference(self, engine):
        nid = await engine.learn_preference("u1", "tone", "formal")
        assert nid is not None
        prefs = await engine.get_preferences("u1")
        assert prefs["tone"] == "formal"

    async def test_get_preferences_by_category(self, engine):
        await engine.learn_preference("u1", "tone", "formal")
        prefs = await engine.get_preferences("u1", category="tone")
        assert prefs["tone"] == "formal"


@pytest.mark.asyncio
class TestIntegration:
    async def test_full_learning_cycle(self, engine):
        for i in range(5):
            await engine.record_experience(
                "u1", f"c{i}", f"exp{i}",
                tools_used=["calc", "search"],
                tools_succeeded=["calc"],
                tools_failed=["search"] if i % 2 == 0 else [],
                user_sentiment="positive",
            )
        await engine.record_tool_usage("u1", "calc", True, 100.0)
        await engine.record_tool_usage("u1", "calc", True, 120.0)
        await engine.record_tool_usage("u1", "search", False, 500.0)
        await engine.learn_fact("u1", "User is a developer")
        await engine.learn_preference("u1", "detail_level", "high")
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.CORRECTION,
            corrected_value="User prefers Python over Java",
            original_value="User prefers Java",
        )
        await engine.process_feedback(fb)
        result = await engine.learn_from_experience("u1")
        profile = await engine.get_learning_profile("u1")
        assert profile["state"]["total_experiences_recorded"] == 5
        assert profile["state"]["total_facts_learned"] >= 1
        ctx = await engine.adapt_for_context("u1", ["calc", "search"], {})
        assert ctx["tool_rankings"][0] == "calc"
