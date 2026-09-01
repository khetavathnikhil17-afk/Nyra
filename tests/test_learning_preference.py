import pytest
from learning.preference_learning import InMemoryPreferenceTracker
from learning.interfaces import Confidence
from learning.knowledge_graph import InMemoryKnowledgeGraph


@pytest.fixture
def kg():
    return InMemoryKnowledgeGraph()


@pytest.fixture
def pt(kg):
    return InMemoryPreferenceTracker(kg)


@pytest.mark.asyncio
class TestPreferenceLearning:
    async def test_learn_preference(self, pt):
        nid = await pt.learn_preference("u1", "detail_level", "high", Confidence.HIGH)
        assert nid is not None

    async def test_get_preferences(self, pt):
        await pt.learn_preference("u1", "tone", "formal", Confidence.HIGH)
        prefs = await pt.get_preferences("u1")
        assert prefs["tone"] == "formal"

    async def test_get_single_category(self, pt):
        await pt.learn_preference("u1", "tone", "formal", Confidence.HIGH)
        prefs = await pt.get_preferences("u1", category="tone")
        assert prefs["tone"] == "formal"

    async def test_get_nonexistent_category(self, pt):
        prefs = await pt.get_preferences("u1", category="nonexistent")
        assert prefs == {}


@pytest.mark.asyncio
class TestPreferenceUpdate:
    async def test_update_preference(self, pt):
        await pt.learn_preference("u1", "tone", "formal", Confidence.HIGH)
        result = await pt.update_preference("u1", "tone", "casual")
        assert result is True
        prefs = await pt.get_preferences("u1")
        assert prefs["tone"] == "casual"

    async def test_update_stores_history_in_kg(self, pt):
        await pt.learn_preference("u1", "tone", "formal", Confidence.HIGH)
        await pt.update_preference("u1", "tone", "casual")
        nodes = await pt._kg.query_nodes(user_id="u1", knowledge_type="preference")
        active = [n for n in nodes if n.is_active]
        assert len(active) == 1
        assert active[0].obj == "casual"


@pytest.mark.asyncio
class TestCommunicationStyle:
    async def test_default_style(self, pt):
        style = await pt.get_communication_style("u1")
        assert style["detail_level"] == "moderate"
        assert style["tone"] == "friendly"

    async def test_customized_style(self, pt):
        await pt.learn_preference("u1", "detail_level", "high", Confidence.HIGH)
        await pt.learn_preference("u1", "tone", "professional", Confidence.HIGH)
        style = await pt.get_communication_style("u1")
        assert style["detail_level"] == "high"
        assert style["tone"] == "professional"


@pytest.mark.asyncio
class TestPreferenceStats:
    async def test_user_stats(self, pt):
        await pt.learn_preference("u1", "tone", "formal", Confidence.HIGH)
        await pt.learn_preference("u1", "humor", "none", Confidence.MEDIUM)
        stats = await pt.get_user_stats("u1")
        assert stats["total_preferences"] == 2
