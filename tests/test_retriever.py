"""Tests for memory.retriever module."""

import time
import pytest
from memory.retriever import HybridRetriever
from memory.interfaces import (
    MemoryRecord,
    MemoryType,
    RelationshipPhase,
    RelationshipState,
    RetrievalQuery,
    RetrievalResult,
)


@pytest.fixture
def retriever():
    return HybridRetriever()


@pytest.fixture
def sample_memories():
    now = time.time()
    return [
        MemoryRecord(
            id="m1",
            content="I love sushi and Japanese food",
            memory_type=MemoryType.PREFERENCE,
            importance=60.0,
            user_id="user1",
            created_at=now - 3600,
            last_accessed=now,
            tags=["food"],
        ),
        MemoryRecord(
            id="m2",
            content="The meeting is at 3pm tomorrow",
            memory_type=MemoryType.SHORT_TERM,
            importance=30.0,
            user_id="user1",
            created_at=now - 7200,
            last_accessed=now - 3600,
        ),
        MemoryRecord(
            id="m3",
            content="We shared a beautiful moment at the park",
            memory_type=MemoryType.RELATIONSHIP,
            importance=80.0,
            user_id="user1",
            created_at=now - 1800,
            last_accessed=now,
            tags=["shared_experience"],
        ),
        MemoryRecord(
            id="m4",
            content="Python is a programming language",
            memory_type=MemoryType.SEMANTIC,
            importance=50.0,
            user_id="user1",
            created_at=now - 86400,
            last_accessed=now - 43200,
        ),
        MemoryRecord(
            id="m5",
            content="Different user memory",
            memory_type=MemoryType.SHORT_TERM,
            importance=40.0,
            user_id="user2",
            created_at=now,
            last_accessed=now,
        ),
    ]


# ============================================================
# Basic retrieval
# ============================================================


@pytest.mark.asyncio
async def test_retrieve_returns_result(retriever):
    query = RetrievalQuery(query="test", user_id="user1")
    result = await retriever.retrieve(query)
    assert isinstance(result, RetrievalResult)
    assert result.memories == []
    assert result.total_candidates == 0


@pytest.mark.asyncio
async def test_retrieve_with_candidates(retriever, sample_memories):
    query = RetrievalQuery(query="sushi food", user_id="user1", max_results=3)
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    assert len(result.memories) <= 3
    assert result.total_candidates == 5


# ============================================================
# Filtering
# ============================================================


@pytest.mark.asyncio
async def test_filter_by_user(retriever, sample_memories):
    query = RetrievalQuery(query="test", user_id="user1")
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    for mem in result.memories:
        assert mem.user_id == "user1"


@pytest.mark.asyncio
async def test_filter_by_importance(retriever, sample_memories):
    query = RetrievalQuery(
        query="test", user_id="user1", min_importance=50.0,
    )
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    for mem in result.memories:
        assert mem.importance >= 50.0


@pytest.mark.asyncio
async def test_filter_by_type(retriever, sample_memories):
    query = RetrievalQuery(
        query="test", user_id="user1",
        memory_types=[MemoryType.PREFERENCE],
    )
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    for mem in result.memories:
        assert mem.memory_type == MemoryType.PREFERENCE


@pytest.mark.asyncio
async def test_filter_by_tags(retriever, sample_memories):
    query = RetrievalQuery(
        query="test", user_id="user1", tags=["food"],
    )
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    assert len(result.memories) == 1
    assert result.memories[0].id == "m1"


# ============================================================
# Ranking
# ============================================================


@pytest.mark.asyncio
async def test_relevance_ranking(retriever, sample_memories):
    query = RetrievalQuery(query="sushi food", user_id="user1", max_results=5)
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    if len(result.memories) >= 2:
        # First result should be more relevant to "sushi food"
        assert result.memories[0].retrieval_score >= result.memories[1].retrieval_score


@pytest.mark.asyncio
async def test_recency_bias(retriever):
    now = time.time()
    fresh = MemoryRecord(
        id="fresh", content="same content here",
        importance=50.0, user_id="user1",
        created_at=now, last_accessed=now,
    )
    old = MemoryRecord(
        id="old", content="same content here",
        importance=50.0, user_id="user1",
        created_at=now - 86400 * 30, last_accessed=now - 86400 * 30,
    )
    query = RetrievalQuery(query="content here", user_id="user1")
    result = await retriever.retrieve(query, candidate_memories=[fresh, old])
    if len(result.memories) == 2:
        assert result.memories[0].id == "fresh"


@pytest.mark.asyncio
async def test_importance_boost(retriever):
    now = time.time()
    important = MemoryRecord(
        id="important", content="test memory",
        importance=90.0, user_id="user1",
        created_at=now - 3600, last_accessed=now,
    )
    trivial = MemoryRecord(
        id="trivial", content="test memory",
        importance=10.0, user_id="user1",
        created_at=now - 3600, last_accessed=now,
    )
    query = RetrievalQuery(query="test memory", user_id="user1")
    result = await retriever.retrieve(query, candidate_memories=[important, trivial])
    if len(result.memories) == 2:
        assert result.memories[0].id == "important"


# ============================================================
# Relationship relevance
# ============================================================


@pytest.mark.asyncio
async def test_relationship_boost(retriever, sample_memories):
    relationship = RelationshipState(
        user_id="user1",
        phase=RelationshipPhase.FRIEND,
        trust_level=0.7,
        intimacy_level=0.5,
        shared_experiences=10,
    )
    query = RetrievalQuery(query="shared moment", user_id="user1")
    result = await retriever.retrieve(
        query, candidate_memories=sample_memories, relationship=relationship,
    )
    assert len(result.memories) > 0
    # The relationship memory should score well
    top_ids = [m.id for m in result.memories[:2]]
    assert "m3" in top_ids


# ============================================================
# Context hint
# ============================================================


@pytest.mark.asyncio
async def test_context_hint(retriever, sample_memories):
    query = RetrievalQuery(
        query="test",
        user_id="user1",
        context_hint="sushi food Japanese",
    )
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    if result.memories:
        # m1 (sushi) should benefit from context hint
        top_ids = [m.id for m in result.memories[:2]]
        assert "m1" in top_ids


# ============================================================
# Max results
# ============================================================


@pytest.mark.asyncio
async def test_max_results(retriever, sample_memories):
    query = RetrievalQuery(query="test", user_id="user1", max_results=2)
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    assert len(result.memories) <= 2


# ============================================================
# Empty inputs
# ============================================================


@pytest.mark.asyncio
async def test_no_candidates(retriever):
    query = RetrievalQuery(query="test", user_id="user1")
    result = await retriever.retrieve(query)
    assert result.memories == []


@pytest.mark.asyncio
async def test_empty_query(retriever, sample_memories):
    query = RetrievalQuery(query="", user_id="user1")
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    assert isinstance(result, RetrievalResult)


# ============================================================
# Strategy
# ============================================================


@pytest.mark.asyncio
async def test_strategy_recorded(retriever, sample_memories):
    query = RetrievalQuery(query="test", user_id="user1")
    result = await retriever.retrieve(query, candidate_memories=sample_memories)
    assert result.strategy_used == "hybrid_keyword"
