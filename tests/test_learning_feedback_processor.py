import pytest
from learning.feedback_processor import InMemoryFeedbackProcessor
from learning.interfaces import (
    Confidence,
    FeedbackRecord,
    FeedbackType,
    KnowledgeNode,
    KnowledgeType,
)
from learning.knowledge_graph import InMemoryKnowledgeGraph


@pytest.fixture
def kg():
    return InMemoryKnowledgeGraph()


@pytest.fixture
def fp(kg):
    return InMemoryFeedbackProcessor(kg)


@pytest.mark.asyncio
class TestFeedbackProcessing:
    async def test_process_correction(self, fp, kg):
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.CORRECTION,
            content="That's wrong",
            target_type="fact",
            target_id="original",
            original_value="old fact",
            corrected_value="new fact",
        )
        result = await fp.process_feedback(fb)
        assert result is True
        assert fb.processed is True
        nodes = await kg.query_nodes(user_id="u1")
        assert len(nodes) >= 1

    async def test_process_confirmation(self, fp, kg):
        await kg.add_node(KnowledgeNode(
            user_id="u1", subject="sky", predicate="is", obj="blue",
            confidence=Confidence.MEDIUM, knowledge_type=KnowledgeType.FACT,
        ))
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.CONFIRMATION,
            content="sky is blue",
        )
        result = await fp.process_feedback(fb)
        assert result is True
        nodes = await kg.query_nodes(user_id="u1", subject="sky")
        assert nodes[0].confidence == Confidence.HIGH

    async def test_process_preference(self, fp, kg):
        fb = FeedbackRecord(
            user_id="u1",
            feedback_type=FeedbackType.PREFERENCE,
            corrected_value="dark mode",
        )
        result = await fp.process_feedback(fb)
        assert result is True
        nodes = await kg.query_nodes(user_id="u1", knowledge_type=KnowledgeType.PREFERENCE)
        assert len(nodes) == 1


@pytest.mark.asyncio
class TestFeedbackSummary:
    async def test_get_feedback_summary(self, fp):
        for _ in range(3):
            await fp.process_feedback(FeedbackRecord(
                user_id="u1", feedback_type=FeedbackType.CONFIRMATION, content="yes",
            ))
        summary = await fp.get_feedback_summary("u1")
        assert summary["total_feedback"] == 3
        assert summary["by_type"]["confirmation"] == 3


@pytest.mark.asyncio
class TestPendingFeedback:
    async def test_get_pending_feedback(self, fp):
        fb = FeedbackRecord(user_id="u1", feedback_type=FeedbackType.CONFIRMATION, content="yes", processed=False)
        await fp.process_feedback(fb)
        pending = await fp.get_pending_feedback("u1")
        assert len(pending) == 0


@pytest.mark.asyncio
class TestFeedbackStats:
    async def test_user_stats(self, fp):
        await fp.process_feedback(FeedbackRecord(user_id="u1", feedback_type=FeedbackType.PRAISE))
        stats = await fp.get_user_stats("u1")
        assert stats["total_feedback"] == 1
        assert stats["processed"] == 1
