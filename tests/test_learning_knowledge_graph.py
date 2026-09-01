import pytest
from learning.interfaces import (
    Confidence,
    KnowledgeEdge,
    KnowledgeNode,
    KnowledgeType,
    LearningSource,
    RelationType,
)
from learning.knowledge_graph import InMemoryKnowledgeGraph


@pytest.fixture
def kg():
    return InMemoryKnowledgeGraph()


@pytest.mark.asyncio
class TestKnowledgeNodeCRUD:
    async def test_add_and_get_node(self, kg):
        node = KnowledgeNode(
            user_id="u1",
            knowledge_type=KnowledgeType.FACT,
            subject="sky",
            predicate="is",
            obj="blue",
            confidence=Confidence.HIGH,
        )
        nid = await kg.add_node(node)
        assert nid == node.id
        retrieved = await kg.get_node(nid)
        assert retrieved is not None
        assert retrieved.subject == "sky"

    async def test_update_node(self, kg):
        node = KnowledgeNode(user_id="u1", subject="a", predicate="b", obj="c")
        await kg.add_node(node)
        node.obj = "d"
        result = await kg.update_node(node)
        assert result is True
        retrieved = await kg.get_node(node.id)
        assert retrieved.obj == "d"

    async def test_update_nonexistent_node(self, kg):
        node = KnowledgeNode(id="nonexistent", user_id="u1")
        result = await kg.update_node(node)
        assert result is False

    async def test_delete_node(self, kg):
        node = KnowledgeNode(user_id="u1", subject="x", predicate="y", obj="z")
        await kg.add_node(node)
        result = await kg.delete_node(node.id)
        assert result is True
        retrieved = await kg.get_node(node.id)
        assert retrieved.is_active is False

    async def test_delete_nonexistent_node(self, kg):
        result = await kg.delete_node("nonexistent")
        assert result is False


@pytest.mark.asyncio
class TestKnowledgeGraphQuery:
    async def _add_nodes(self, kg):
        nodes = [
            KnowledgeNode(user_id="u1", knowledge_type=KnowledgeType.FACT, subject="python", predicate="is", obj="programming language", tags=["code"]),
            KnowledgeNode(user_id="u1", knowledge_type=KnowledgeType.PREFERENCE, subject="user", predicate="likes", obj="python", tags=["code"]),
            KnowledgeNode(user_id="u2", knowledge_type=KnowledgeType.FACT, subject="java", predicate="is", obj="programming language", tags=["code"]),
            KnowledgeNode(user_id="u1", knowledge_type=KnowledgeType.FACT, subject="cat", predicate="is", obj="animal", tags=["pets"]),
        ]
        for n in nodes:
            await kg.add_node(n)
        return nodes

    async def test_query_by_user(self, kg):
        await self._add_nodes(kg)
        results = await kg.query_nodes(user_id="u1")
        assert len(results) == 3

    async def test_query_by_type(self, kg):
        await self._add_nodes(kg)
        results = await kg.query_nodes(user_id="u1", knowledge_type=KnowledgeType.PREFERENCE)
        assert len(results) == 1
        assert results[0].predicate == "likes"

    async def test_query_by_subject(self, kg):
        await self._add_nodes(kg)
        results = await kg.query_nodes(user_id="u1", subject="python")
        assert len(results) == 1

    async def test_query_by_tags(self, kg):
        await self._add_nodes(kg)
        results = await kg.query_nodes(user_id="u1", tags=["pets"])
        assert len(results) == 1
        assert results[0].subject == "cat"

    async def test_query_respects_limit(self, kg):
        for i in range(50):
            await kg.add_node(KnowledgeNode(user_id="u1", subject=f"item{i}", predicate="is", obj=f"val{i}"))
        results = await kg.query_nodes(user_id="u1", limit=10)
        assert len(results) == 10


@pytest.mark.asyncio
class TestKnowledgeGraphSearch:
    async def test_search_finds_match(self, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="python", predicate="is", obj="snake"))
        results = await kg.search_nodes(user_id="u1", query="python")
        assert len(results) >= 1

    async def test_search_no_match(self, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="dog", predicate="is", obj="animal"))
        results = await kg.search_nodes(user_id="u1", query="python")
        assert len(results) == 0

    async def test_search_respects_limit(self, kg):
        for i in range(20):
            await kg.add_node(KnowledgeNode(user_id="u1", subject=f"item{i}", predicate="has", obj="common_value"))
        results = await kg.search_nodes(user_id="u1", query="common_value", limit=5)
        assert len(results) == 5


@pytest.mark.asyncio
class TestKnowledgeGraphEdges:
    async def test_add_and_get_edges(self, kg):
        n1 = KnowledgeNode(user_id="u1", subject="a", predicate="b", obj="c")
        n2 = KnowledgeNode(user_id="u1", subject="d", predicate="e", obj="f")
        await kg.add_node(n1)
        await kg.add_node(n2)
        edge = KnowledgeEdge(source_node_id=n1.id, target_node_id=n2.id, relation=RelationType.RELATED_TO)
        eid = await kg.add_edge(edge)
        assert eid == edge.id
        edges = await kg.get_edges(n1.id, direction="outgoing")
        assert len(edges) == 1

    async def test_get_edges_bidirectional(self, kg):
        n1 = KnowledgeNode(user_id="u1", subject="a", predicate="b", obj="c")
        n2 = KnowledgeNode(user_id="u1", subject="d", predicate="e", obj="f")
        await kg.add_node(n1)
        await kg.add_node(n2)
        await kg.add_edge(KnowledgeEdge(source_node_id=n1.id, target_node_id=n2.id))
        edges = await kg.get_edges(n2.id, direction="incoming")
        assert len(edges) == 1

    async def test_get_related_nodes(self, kg):
        n1 = KnowledgeNode(user_id="u1", subject="a", predicate="b", obj="c")
        n2 = KnowledgeNode(user_id="u1", subject="d", predicate="e", obj="f")
        await kg.add_node(n1)
        await kg.add_node(n2)
        await kg.add_edge(KnowledgeEdge(source_node_id=n1.id, target_node_id=n2.id, relation=RelationType.KNOWS))
        related = await kg.get_related_nodes(n1.id, relation=RelationType.KNOWS)
        assert len(related) == 1
        assert related[0].id == n2.id

    async def test_get_related_nodes_no_match(self, kg):
        n1 = KnowledgeNode(user_id="u1", subject="a", predicate="b", obj="c")
        await kg.add_node(n1)
        related = await kg.get_related_nodes(n1.id)
        assert len(related) == 0


@pytest.mark.asyncio
class TestKnowledgeGraphFacts:
    async def test_get_facts_for_entity(self, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="Alice", predicate="is", obj="tall"))
        await kg.add_node(KnowledgeNode(user_id="u1", subject="Alice", predicate="likes", obj="music"))
        await kg.add_node(KnowledgeNode(user_id="u1", subject="Bob", predicate="is", obj="short"))
        facts = await kg.get_facts_for_entity("u1", "Alice")
        assert len(facts) == 2


@pytest.mark.asyncio
class TestKnowledgeGraphStats:
    async def test_get_user_stats(self, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", knowledge_type=KnowledgeType.FACT, subject="a", predicate="b", obj="c"))
        await kg.add_node(KnowledgeNode(user_id="u1", knowledge_type=KnowledgeType.PREFERENCE, subject="d", predicate="e", obj="f"))
        stats = await kg.get_user_stats("u1")
        assert stats["total_nodes"] == 2
        assert stats["type_distribution"]["fact"] == 1
        assert stats["type_distribution"]["preference"] == 1

    async def test_compact_merges_duplicates(self, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="sky", predicate="is", obj="blue", confidence=Confidence.MEDIUM))
        await kg.add_node(KnowledgeNode(user_id="u1", subject="sky", predicate="is", obj="blue", confidence=Confidence.HIGH))
        result = await kg.compact("u1")
        assert result["merged"] == 1
        assert result["remaining"] == 1
