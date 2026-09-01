"""Tests for memory.consolidator module."""

import time
import pytest
from memory.consolidator import MemoryConsolidator
from memory.interfaces import ConsolidationAction, MemoryRecord, MemoryType


@pytest.fixture
def consolidator():
    return MemoryConsolidator()


@pytest.fixture
def sample_memories():
    now = time.time()
    return [
        MemoryRecord(
            id="m1",
            content="I love sushi",
            importance=60.0,
            user_id="user1",
            created_at=now - 3600,
            last_accessed=now,
            access_count=3,
        ),
        MemoryRecord(
            id="m2",
            content="I love sushi and Japanese food",
            importance=55.0,
            user_id="user1",
            created_at=now - 1800,
            last_accessed=now,
            access_count=1,
        ),
        MemoryRecord(
            id="m3",
            content="The meeting is at 3pm",
            importance=30.0,
            user_id="user1",
            created_at=now - 86400 * 40,
            last_accessed=now - 86400 * 40,
            access_count=0,
        ),
        MemoryRecord(
            id="m4",
            content="I love sushi",
            importance=58.0,
            user_id="user1",
            created_at=now - 900,
            last_accessed=now,
            access_count=5,
        ),
    ]


# ============================================================
# Basic consolidation
# ============================================================


@pytest.mark.asyncio
async def test_consolidate_returns_actions(consolidator):
    actions = await consolidator.consolidate([])
    assert isinstance(actions, list)
    assert len(actions) == 0


@pytest.mark.asyncio
async def test_consolidate_with_memories(consolidator, sample_memories):
    actions = await consolidator.consolidate(sample_memories)
    assert isinstance(actions, list)
    # Should find duplicates (m1, m2, m4 are similar)
    # and possibly archive m3 (old, low importance)


# ============================================================
# Duplicate detection
# ============================================================


@pytest.mark.asyncio
async def test_exact_duplicates(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="hello world", importance=50.0, user_id="u1",
                      created_at=now, last_accessed=now),
        MemoryRecord(id="b", content="hello world", importance=50.0, user_id="u1",
                      created_at=now, last_accessed=now),
    ]
    actions = await consolidator.consolidate(memories)
    dedup_actions = [a for a in actions if a.action_type == "deduplicate"]
    assert len(dedup_actions) >= 1


@pytest.mark.asyncio
async def test_no_duplicates(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="completely different text about cats",
                      importance=50.0, user_id="u1", created_at=now, last_accessed=now),
        MemoryRecord(id="b", content="another unrelated topic about dogs",
                      importance=50.0, user_id="u1", created_at=now, last_accessed=now),
    ]
    actions = await consolidator.consolidate(memories)
    dedup_actions = [a for a in actions if a.action_type == "deduplicate"]
    assert len(dedup_actions) == 0


# ============================================================
# Similar memory merging
# ============================================================


@pytest.mark.asyncio
async def test_similar_memories_merged(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="I love sushi very much",
                      importance=60.0, user_id="u1", created_at=now, last_accessed=now),
        MemoryRecord(id="b", content="I love sushi very much indeed",
                      importance=55.0, user_id="u1", created_at=now, last_accessed=now),
    ]
    actions = await consolidator.consolidate(memories)
    merge_actions = [a for a in actions if a.action_type == "merge"]
    assert len(merge_actions) >= 1
    assert merge_actions[0].merged_content is not None


# ============================================================
# Strengthen
# ============================================================


@pytest.mark.asyncio
async def test_frequently_accessed_strengthened(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="Important fact about AI",
                      importance=50.0, user_id="u1", created_at=now,
                      last_accessed=now, access_count=5),
    ]
    actions = await consolidator.consolidate(memories)
    strengthen_actions = [a for a in actions if a.action_type == "strengthen"]
    assert len(strengthen_actions) == 1
    assert strengthen_actions[0].new_importance > 50.0


@pytest.mark.asyncio
async def test_infrequent_not_strengthened(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="Rarely accessed fact",
                      importance=50.0, user_id="u1", created_at=now,
                      last_accessed=now, access_count=1),
    ]
    actions = await consolidator.consolidate(memories)
    strengthen_actions = [a for a in actions if a.action_type == "strengthen"]
    assert len(strengthen_actions) == 0


# ============================================================
# Archive
# ============================================================


@pytest.mark.asyncio
async def test_stale_low_importance_archived(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="Old unimportant note",
                      importance=20.0, user_id="u1",
                      created_at=now - 86400 * 40,
                      last_accessed=now - 86400 * 40,
                      access_count=0),
    ]
    actions = await consolidator.consolidate(memories)
    archive_actions = [a for a in actions if a.action_type == "archive"]
    assert len(archive_actions) == 1


@pytest.mark.asyncio
async def test_important_not_archived(consolidator):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="Important old fact",
                      importance=80.0, user_id="u1",
                      created_at=now - 86400 * 40,
                      last_accessed=now - 86400 * 40,
                      access_count=0),
    ]
    actions = await consolidator.consolidate(memories)
    archive_actions = [a for a in actions if a.action_type == "archive"]
    assert len(archive_actions) == 0


# ============================================================
# Content similarity
# ============================================================


def test_content_similarity_identical(consolidator):
    sim = consolidator._content_similarity("hello world", "hello world")
    assert sim == 1.0


def test_content_similarity_different(consolidator):
    sim = consolidator._content_similarity("cats are cute", "dogs are loyal")
    assert sim < 0.5


def test_content_similarity_partial(consolidator):
    sim = consolidator._content_similarity(
        "I love sushi food", "I love sushi restaurant",
    )
    assert 0.3 < sim < 0.9
