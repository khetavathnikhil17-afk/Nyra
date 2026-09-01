"""Tests for memory.memory_manager module."""

import time
import pytest
from unittest.mock import AsyncMock, MagicMock
from memory.memory_manager import MemoryManager
from memory.interfaces import (
    MemoryRecord,
    MemoryType,
    RelationshipPhase,
    RelationshipState,
    UserPreferences,
)


@pytest.fixture
def manager():
    return MemoryManager()


@pytest.fixture
def mock_backend():
    backend = AsyncMock()
    backend.add.return_value = {"id": "backend_123"}
    backend.search.return_value = {
        "results": [
            {"id": "m1", "memory": "test memory", "score": 0.8, "importance": 0.6},
        ]
    }
    backend.get_all.return_value = {
        "results": [
            {"id": "m1", "memory": "test memory", "importance": 0.6},
        ]
    }
    backend.delete.return_value = True
    return backend


# ============================================================
# Lifecycle
# ============================================================


@pytest.mark.asyncio
async def test_initialize(manager):
    assert not manager.is_ready
    await manager.initialize()
    assert manager.is_ready


@pytest.mark.asyncio
async def test_shutdown(manager):
    await manager.initialize()
    await manager.shutdown()
    assert not manager.is_ready


# ============================================================
# Add (storage)
# ============================================================


@pytest.mark.asyncio
async def test_add_returns_dict(manager):
    result = await manager.add("I love sushi", "user1")
    assert isinstance(result, dict)
    assert "id" in result
    assert "importance" in result
    assert "memory_type" in result


@pytest.mark.asyncio
async def test_add_stores_in_cache(manager):
    await manager.add("test memory", "user1")
    assert "user1" in manager._memory_cache
    assert len(manager._memory_cache["user1"]) == 1


@pytest.mark.asyncio
async def test_add_importance_range(manager):
    result = await manager.add("test", "user1")
    assert 0.0 <= result["importance"] <= 100.0


@pytest.mark.asyncio
async def test_add_with_context(manager):
    result = await manager.add(
        "Remember this: my birthday is June 15",
        "user1",
        context={"sentiment": "positive", "explicit_request": True},
    )
    assert result["importance"] > 0


@pytest.mark.asyncio
async def test_add_backend_called(manager, mock_backend):
    manager._backend = mock_backend
    result = await manager.add("test memory", "user1")
    mock_backend.add.assert_called_once()


@pytest.mark.asyncio
async def test_add_backend_failure_graceful(manager):
    backend = AsyncMock()
    backend.add.side_effect = Exception("Backend down")
    manager._backend = backend
    result = await manager.add("test", "user1")
    # Should not raise
    assert "id" in result


# ============================================================
# Search (retrieval)
# ============================================================


@pytest.mark.asyncio
async def test_search_returns_dict(manager):
    await manager.add("sushi is my favorite food", "user1")
    result = await manager.search("sushi", "user1")
    assert isinstance(result, dict)
    assert "results" in result


@pytest.mark.asyncio
async def test_search_returns_memories(manager):
    await manager.add("I love Python coding", "user1")
    result = await manager.search("Python", "user1")
    assert len(result["results"]) > 0


@pytest.mark.asyncio
async def test_search_limit(manager):
    for i in range(5):
        await manager.add(f"memory {i} about topic {i}", "user1")
    result = await manager.search("memory", "user1", limit=2)
    assert len(result["results"]) <= 2


@pytest.mark.asyncio
async def test_search_backend_fallback(manager, mock_backend):
    manager._backend = mock_backend
    result = await manager.search("test", "user1")
    assert "results" in result


@pytest.mark.asyncio
async def test_search_backend_failure_graceful(manager):
    backend = AsyncMock()
    backend.get_all.side_effect = Exception("Backend error")
    manager._backend = backend
    result = await manager.search("test", "user1")
    assert result == {"results": []}


# ============================================================
# Get all
# ============================================================


@pytest.mark.asyncio
async def test_get_all_returns_dict(manager):
    await manager.add("memory 1", "user1")
    result = await manager.get_all("user1")
    assert isinstance(result, dict)
    assert "results" in result


@pytest.mark.asyncio
async def test_get_all_includes_memories(manager):
    await manager.add("memory 1", "user1")
    result = await manager.get_all("user1")
    assert len(result["results"]) >= 1


# ============================================================
# Delete
# ============================================================


@pytest.mark.asyncio
async def test_delete_removes_from_cache(manager):
    await manager.add("test memory", "user1")
    mem_id = manager._memory_cache["user1"][0].id
    result = await manager.delete(mem_id)
    assert result is True
    assert len(manager._memory_cache["user1"]) == 0


@pytest.mark.asyncio
async def test_delete_nonexistent(manager):
    result = await manager.delete("nonexistent_id")
    assert result is False


@pytest.mark.asyncio
async def test_delete_backend_called(manager, mock_backend):
    manager._backend = mock_backend
    # Ensure cache is empty so delete falls through to backend
    manager._memory_cache["user1"] = []
    result = await manager.delete("backend_123")
    assert result is True
    mock_backend.delete.assert_called_once_with("backend_123")


# ============================================================
# Consolidation
# ============================================================


@pytest.mark.asyncio
async def test_consolidate_returns_list(manager):
    for i in range(3):
        await manager.add(f"memory {i}", "user1")
    result = await manager.consolidate("user1")
    assert isinstance(result, list)


# ============================================================
# Forgetting
# ============================================================


@pytest.mark.asyncio
async def test_forget_returns_list(manager):
    result = await manager.forget("user1")
    assert isinstance(result, list)


@pytest.mark.asyncio
async def test_forget_session_ended(manager):
    # Add a session-scoped memory
    from memory.interfaces import ExpiryPolicy
    record = MemoryRecord(
        content="session memory",
        user_id="user1",
        expiry_policy=ExpiryPolicy.SESSION,
        importance=10.0,
    )
    manager._memory_cache["user1"] = [record]
    result = await manager.forget("user1", session_ended=True)
    assert len(result) >= 1


# ============================================================
# Relationship
# ============================================================


@pytest.mark.asyncio
async def test_get_relationship_default(manager):
    state = manager.get_relationship("user1")
    assert isinstance(state, RelationshipState)
    assert state.user_id == "user1"
    assert state.phase == RelationshipPhase.STRANGER


@pytest.mark.asyncio
async def test_get_relationship_cached(manager):
    state1 = manager.get_relationship("user1")
    state2 = manager.get_relationship("user1")
    assert state1 is state2


@pytest.mark.asyncio
async def test_relationship_updated_on_add(manager):
    await manager.add(
        "We went to the park together",
        "user1",
        sentiment="positive",
    )
    state = manager.get_relationship("user1")
    assert state.conversation_count == 1


# ============================================================
# Preferences
# ============================================================


@pytest.mark.asyncio
async def test_get_preferences_default(manager):
    prefs = manager.get_preferences("user1")
    assert isinstance(prefs, UserPreferences)
    assert prefs.user_id == "user1"


@pytest.mark.asyncio
async def test_get_preferences_cached(manager):
    prefs1 = manager.get_preferences("user1")
    prefs2 = manager.get_preferences("user1")
    assert prefs1 is prefs2


@pytest.mark.asyncio
async def test_preferences_updated_on_add(manager):
    await manager.add(
        "I love sushi and Japanese food",
        "user1",
    )
    prefs = manager.get_preferences("user1")
    assert "food" in prefs.preferences


# ============================================================
# Multiple users
# ============================================================


@pytest.mark.asyncio
async def test_separate_user_caches(manager):
    await manager.add("user1 memory", "user1")
    await manager.add("user2 memory", "user2")
    assert len(manager._memory_cache["user1"]) == 1
    assert len(manager._memory_cache["user2"]) == 1


# ============================================================
# Duck-typed interface
# ============================================================


@pytest.mark.asyncio
async def test_implements_add_method(manager):
    assert hasattr(manager, "add")
    assert callable(manager.add)


@pytest.mark.asyncio
async def test_implements_search_method(manager):
    assert hasattr(manager, "search")
    assert callable(manager.search)


@pytest.mark.asyncio
async def test_implements_get_all_method(manager):
    assert hasattr(manager, "get_all")
    assert callable(manager.get_all)


@pytest.mark.asyncio
async def test_implements_delete_method(manager):
    assert hasattr(manager, "delete")
    assert callable(manager.delete)
