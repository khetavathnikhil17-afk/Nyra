"""Tests for memory.forgetting module."""

import time
import pytest
from memory.forgetting import MemoryForgetter
from memory.interfaces import (
    ExpiryPolicy,
    ForgettingDecision,
    MemoryRecord,
    MemoryType,
)


@pytest.fixture
def forgetter():
    return MemoryForgetter()


# ============================================================
# Basic evaluation
# ============================================================


@pytest.mark.asyncio
async def test_evaluate_empty(forgetter):
    decisions = await forgetter.evaluate([])
    assert decisions == []


@pytest.mark.asyncio
async def test_evaluate_returns_list(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(id="m1", content="test", user_id="u1",
                      created_at=now, last_accessed=now),
    ]
    decisions = await forgetter.evaluate(memories)
    assert isinstance(decisions, list)


# ============================================================
# Session expiry
# ============================================================


@pytest.mark.asyncio
async def test_session_expired(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="session memory", user_id="u1",
            expiry_policy=ExpiryPolicy.SESSION,
            created_at=now, last_accessed=now,
        ),
    ]
    decisions = await forgetter.evaluate(memories, session_ended=True)
    assert len(decisions) == 1
    assert decisions[0].category == "temporary"


@pytest.mark.asyncio
async def test_session_not_ended(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="session memory", user_id="u1",
            expiry_policy=ExpiryPolicy.SESSION,
            created_at=now, last_accessed=now,
        ),
    ]
    decisions = await forgetter.evaluate(memories, session_ended=False)
    assert len(decisions) == 0


# ============================================================
# Time-based expiry
# ============================================================


@pytest.mark.asyncio
async def test_short_lived_expired(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="old short-lived", user_id="u1",
            expiry_policy=ExpiryPolicy.SHORT_LIVED,
            created_at=now - 7200,  # 2 hours ago
            last_accessed=now - 7200,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 1
    assert decisions[0].category == "old"


@pytest.mark.asyncio
async def test_short_lived_not_expired(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="fresh short-lived", user_id="u1",
            expiry_policy=ExpiryPolicy.SHORT_LIVED,
            created_at=now - 1800,  # 30 min ago
            last_accessed=now,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


@pytest.mark.asyncio
async def test_never_expires(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="permanent memory", user_id="u1",
            memory_type=MemoryType.LONG_TERM,
            expiry_policy=ExpiryPolicy.NEVER,
            created_at=now - 86400 * 365,
            last_accessed=now - 86400 * 365,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


# ============================================================
# Low importance forgetting
# ============================================================


@pytest.mark.asyncio
async def test_low_importance_forgotten(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="unimportant old thing", user_id="u1",
            importance=10.0,
            created_at=now - 86400 * 2,
            last_accessed=now - 86400 * 2,
            access_count=0,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 1
    assert decisions[0].category == "low_value"


@pytest.mark.asyncio
async def test_high_importance_preserved(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="important thing", user_id="u1",
            importance=85.0,
            created_at=now - 86400 * 2,
            last_accessed=now - 86400 * 2,
            access_count=0,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


# ============================================================
# Preservation rules
# ============================================================


@pytest.mark.asyncio
async def test_relationship_type_preserved(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="our bond", user_id="u1",
            memory_type=MemoryType.RELATIONSHIP,
            importance=5.0,
            created_at=now - 86400 * 100,
            last_accessed=now - 86400 * 100,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


@pytest.mark.asyncio
async def test_preference_type_preserved(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="favorite food is pizza", user_id="u1",
            memory_type=MemoryType.PREFERENCE,
            importance=5.0,
            created_at=now - 86400 * 100,
            last_accessed=now - 86400 * 100,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


@pytest.mark.asyncio
async def test_critical_importance_preserved(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="life-changing event", user_id="u1",
            importance=95.0,
            expiry_policy=ExpiryPolicy.WEEKLY,
            created_at=now - 86400 * 40,
            last_accessed=now - 86400 * 40,
            access_count=0,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 0


# ============================================================
# Short-term memory expiry
# ============================================================


@pytest.mark.asyncio
async def test_short_term_aged_out(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="quick note", user_id="u1",
            memory_type=MemoryType.SHORT_TERM,
            importance=35.0,
            created_at=now - 86400 * 3,
            last_accessed=now - 86400 * 3,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 1
    assert decisions[0].category == "temporary"


# ============================================================
# Duplicate detection
# ============================================================


@pytest.mark.asyncio
async def test_find_duplicates(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="hello world", importance=50.0,
                      user_id="u1", created_at=now, last_accessed=now),
        MemoryRecord(id="b", content="hello world", importance=50.0,
                      user_id="u1", created_at=now, last_accessed=now),
        MemoryRecord(id="c", content="different content", importance=50.0,
                      user_id="u1", created_at=now, last_accessed=now),
    ]
    decisions = await forgetter.find_duplicates(memories)
    assert len(decisions) == 1
    assert decisions[0].category == "duplicate"


@pytest.mark.asyncio
async def test_no_duplicates(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(id="a", content="cats are cute", importance=50.0,
                      user_id="u1", created_at=now, last_accessed=now),
        MemoryRecord(id="b", content="dogs are loyal", importance=50.0,
                      user_id="u1", created_at=now, last_accessed=now),
    ]
    decisions = await forgetter.find_duplicates(memories)
    assert len(decisions) == 0


# ============================================================
# Gradual decay
# ============================================================


@pytest.mark.asyncio
async def test_gradual_decay_forgotten(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="old forgotten thing", user_id="u1",
            importance=15.0,
            expiry_policy=ExpiryPolicy.GRADUAL,
            created_at=now - 86400 * 120,  # 120 days ago
            last_accessed=now - 86400 * 120,
            access_count=0,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    assert len(decisions) == 1


@pytest.mark.asyncio
async def test_gradual_decay_frequent_access_preserved(forgetter):
    now = time.time()
    memories = [
        MemoryRecord(
            id="m1", content="frequently accessed old thing", user_id="u1",
            memory_type=MemoryType.LONG_TERM,
            importance=40.0,
            expiry_policy=ExpiryPolicy.GRADUAL,
            created_at=now - 86400 * 60,
            last_accessed=now - 86400 * 2,
            access_count=20,
        ),
    ]
    decisions = await forgetter.evaluate(memories)
    # Should not be forgotten due to access count
    assert len(decisions) == 0
