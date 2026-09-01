"""
Persistence Tests — AI State persistence, checkpointing, and recovery.

Tests the full persistence layer:
- AIStateModel CRUD operations
- AIStatePersistenceService save/load/delete
- AICheckpointManager auto-checkpointing
- AIStateRecoveryService full recovery
- AIMemoryMetadataModel operations
- ConversationSummaryModel operations
- Version tracking
- Multi-user isolation
"""

import pytest
import uuid
import time
from datetime import datetime, timezone

from database.engine import async_session_factory
from persistence.models import AIStateModel, AIMemoryMetadataModel, ConversationSummaryModel
from persistence.service import AIStatePersistenceService, STATE_TYPES
from persistence.checkpoint import AICheckpointManager
from persistence.recovery import AIStateRecoveryService


# ─── Helpers ────────────────────────────────────────────────────────────────


def _uid() -> str:
    return f"u_{uuid.uuid4().hex[:8]}"


def _emotion_data() -> dict:
    return {
        "snapshot": {
            "emotion_vector": {"valence": 0.5, "arousal": 0.3, "dominance": 0.6},
            "current_emotion": "joy",
            "mood": {
                "mood_type": "content",
                "intensity": 0.4,
                "stability": 0.8,
                "created_at": 1700000000.0,
                "last_influenced": 1700000000.0,
                "influence_count": 5,
                "decay_accumulator": 0.1,
            },
            "intensity": 0.4,
            "stability": 0.8,
            "energy_level": 0.6,
            "social_engagement": 0.5,
            "confidence": 0.7,
            "timestamp": 1700000000.0,
            "user_id": "test_user",
            "mood_label": "warm_happy",
        },
        "mood": {"mood_type": "content", "intensity": 0.4},
        "relationship": {
            "trust_level": 0.5,
            "comfort_level": 0.4,
            "familiarity_level": 0.3,
            "shared_experiences": 5,
            "conversation_count": 10,
            "last_interaction_timestamp": 1700000000.0,
            "phase": "familiar",
            "positive_interactions": 8,
            "negative_interactions": 2,
        },
    }


def _personality_data() -> dict:
    return {
        "warmth": 0.7,
        "humor": 0.6,
        "empathy": 0.8,
        "assertiveness": 0.4,
        "playfulness": 0.65,
    }


def _adaptation_data() -> dict:
    return {
        "user_id": "test_user",
        "style_offsets": {"tone": 0.1, "length": -0.05},
        "humor_adjustment": 0.08,
        "depth_adjustment": 0.12,
        "formality_adjustment": -0.03,
        "pace_adjustment": 0.0,
        "total_interactions": 25,
        "adaptation_rate": 0.06,
    }


def _learning_data() -> dict:
    return {
        "user_id": "test_user",
        "state": {
            "total_facts_learned": 15,
            "total_patterns_detected": 3,
            "total_feedback_processed": 8,
            "total_experiences_recorded": 20,
        },
        "knowledge_graph": {"total_nodes": 15, "total_edges": 5},
        "experiences": {"total": 20},
        "feedback": {"total": 8},
        "patterns": {"total": 3},
        "preferences": {"total": 5},
        "adaptations": {"total": 2},
    }


# ─── Service Tests ──────────────────────────────────────────────────────────


class TestAIStatePersistenceService:
    """Test the core persistence service."""

    @pytest.mark.asyncio
    async def test_save_and_load_state(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        state_id = await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        assert state_id is not None

        loaded = await svc.load_state(uid, "emotion_snapshot")
        assert loaded is not None
        assert loaded["snapshot"]["emotion_vector"]["valence"] == 0.5
        assert loaded["relationship"]["phase"] == "familiar"

    @pytest.mark.asyncio
    async def test_save_updates_version(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        id1 = await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        id2 = await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        assert id1 == id2  # Same record, version incremented

        loaded = await svc.load_state(uid, "emotion_snapshot")
        assert loaded is not None

    @pytest.mark.asyncio
    async def test_load_returns_none_for_missing(self):
        svc = AIStatePersistenceService(async_session_factory)
        loaded = await svc.load_state(_uid(), "emotion_snapshot")
        assert loaded is None

    @pytest.mark.asyncio
    async def test_load_all_states(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        await svc.save_state(uid, "personality_traits", _personality_data())
        await svc.save_state(uid, "learning_state", _learning_data())

        all_states = await svc.load_all_states(uid)
        assert len(all_states) == 3
        assert "emotion_snapshot" in all_states
        assert "personality_traits" in all_states
        assert "learning_state" in all_states

    @pytest.mark.asyncio
    async def test_delete_state(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        count = await svc.delete_state(uid, "emotion_snapshot")
        assert count == 1

        loaded = await svc.load_state(uid, "emotion_snapshot")
        assert loaded is None

    @pytest.mark.asyncio
    async def test_delete_all_user_states(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        await svc.save_state(uid, "personality_traits", _personality_data())

        count = await svc.delete_state(uid)
        assert count == 2

        loaded = await svc.load_all_states(uid)
        assert len(loaded) == 0

    @pytest.mark.asyncio
    async def test_invalid_state_type_raises(self):
        svc = AIStatePersistenceService(async_session_factory)
        with pytest.raises(ValueError, match="Unknown state_type"):
            await svc.save_state(_uid(), "nonexistent_type", {})

    @pytest.mark.asyncio
    async def test_multi_user_isolation(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid1, uid2 = _uid(), _uid()

        data1 = _emotion_data()
        data1["snapshot"]["intensity"] = 0.9
        data2 = _emotion_data()
        data2["snapshot"]["intensity"] = 0.2

        await svc.save_state(uid1, "emotion_snapshot", data1)
        await svc.save_state(uid2, "emotion_snapshot", data2)

        loaded1 = await svc.load_state(uid1, "emotion_snapshot")
        loaded2 = await svc.load_state(uid2, "emotion_snapshot")

        assert loaded1["snapshot"]["intensity"] == 0.9
        assert loaded2["snapshot"]["intensity"] == 0.2

    @pytest.mark.asyncio
    async def test_user_state_summary(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        await svc.save_state(uid, "personality_traits", _personality_data())

        summary = await svc.get_user_state_summary(uid)
        assert summary["user_id"] == uid
        assert summary["total_state_records"] == 2
        assert "emotion_snapshot" in summary["state_types"]
        assert "personality_traits" in summary["state_types"]


# ─── Checkpoint Tests ───────────────────────────────────────────────────────


class TestAICheckpointManager:
    """Test the checkpoint manager."""

    @pytest.mark.asyncio
    async def test_create_checkpoint(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc)
        uid = _uid()

        checkpoint_id = await mgr.checkpoint_from_engines(
            uid,
            working_memory={"last_topic": "weather", "turn_count": 5},
        )
        assert checkpoint_id is not None

        restored = await svc.restore_checkpoint(uid, checkpoint_id)
        assert "working_memory" in restored
        assert restored["working_memory"]["last_topic"] == "weather"

    @pytest.mark.asyncio
    async def test_should_checkpoint_timing(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc, checkpoint_interval_seconds=10.0)
        uid = _uid()

        assert mgr.should_checkpoint(uid) is True

        await mgr.checkpoint_from_engines(uid, working_memory={})
        assert mgr.should_checkpoint(uid) is False

    @pytest.mark.asyncio
    async def test_auto_checkpoint_disabled(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc, auto_checkpoint_enabled=False)

        assert mgr.should_checkpoint(_uid()) is False

    @pytest.mark.asyncio
    async def test_checkpoint_stats(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc)
        uid = _uid()

        await mgr.checkpoint_from_engines(uid, working_memory={})
        stats = mgr.get_stats()

        assert stats["total_checkpoints"] == 1
        assert uid in stats["last_checkpoint_times"]


# ─── Recovery Tests ─────────────────────────────────────────────────────────


class TestAIStateRecoveryService:
    """Test the recovery service."""

    @pytest.mark.asyncio
    async def test_get_recovery_status(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc)
        recovery = AIStateRecoveryService(svc, mgr)
        uid = _uid()

        status = await recovery.get_recovery_status(uid)
        assert status["user_id"] == uid
        assert status["can_recover"] is False

        # Add some state
        await svc.save_state(uid, "emotion_snapshot", _emotion_data())
        status = await recovery.get_recovery_status(uid)
        assert status["can_recover"] is True
        assert "emotion_snapshot" in status["available_state_types"]

    @pytest.mark.asyncio
    async def test_recover_user_state_empty(self):
        svc = AIStatePersistenceService(async_session_factory)
        mgr = AICheckpointManager(svc)
        recovery = AIStateRecoveryService(svc, mgr)

        report = await recovery.recover_user_state(_uid())
        assert report["recovered_count"] == 0
        assert report["failed_count"] == 0


# ─── Memory Metadata Tests ──────────────────────────────────────────────────


class TestAIMemoryMetadata:
    """Test memory metadata persistence."""

    @pytest.mark.asyncio
    async def test_save_and_load_metadata(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        record_id = await svc.save_memory_metadata(
            uid, "mem_001", "User likes Italian food",
            memory_type="preference",
            importance=0.8,
            category="food",
            tags=["food", "italian"],
        )
        assert record_id is not None

        metas = await svc.load_memory_metadata(uid)
        assert len(metas) == 1
        assert metas[0]["memory_id"] == "mem_001"
        assert metas[0]["importance"] == 0.8
        assert metas[0]["category"] == "food"
        assert "food" in metas[0]["tags"]

    @pytest.mark.asyncio
    async def test_save_updates_existing(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        id1 = await svc.save_memory_metadata(
            uid, "mem_001", "Original content",
            importance=0.5,
        )
        id2 = await svc.save_memory_metadata(
            uid, "mem_001", "Updated content",
            importance=0.9,
        )
        assert id1 == id2

        metas = await svc.load_memory_metadata(uid)
        assert len(metas) == 1
        assert metas[0]["importance"] == 0.9

    @pytest.mark.asyncio
    async def test_metadata_ordered_by_importance(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_memory_metadata(uid, "mem_low", "Low", importance=0.2)
        await svc.save_memory_metadata(uid, "mem_high", "High", importance=0.9)
        await svc.save_memory_metadata(uid, "mem_mid", "Mid", importance=0.5)

        metas = await svc.load_memory_metadata(uid)
        assert metas[0]["importance"] == 0.9
        assert metas[1]["importance"] == 0.5
        assert metas[2]["importance"] == 0.2


# ─── Conversation Summary Tests ─────────────────────────────────────────────


class TestConversationSummary:
    """Test conversation summary persistence."""

    @pytest.mark.asyncio
    async def test_save_and_load_summary(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        record_id = await svc.save_conversation_summary(
            uid, "conv_001", "User discussed weather and food preferences",
            key_topics=["weather", "food"],
            emotional_arc="positive",
            relationship_impact=0.3,
            importance_score=0.7,
            message_count=12,
            duration_seconds=300.0,
        )
        assert record_id is not None

        summaries = await svc.load_conversation_summaries(uid)
        assert len(summaries) == 1
        assert summaries[0]["conversation_id"] == "conv_001"
        assert summaries[0]["emotional_arc"] == "positive"
        assert summaries[0]["message_count"] == 12
        assert "weather" in summaries[0]["key_topics"]

    @pytest.mark.asyncio
    async def test_summaries_ordered_by_recency(self):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        await svc.save_conversation_summary(uid, "conv_old", "Old summary")
        await svc.save_conversation_summary(uid, "conv_new", "New summary")

        summaries = await svc.load_conversation_summaries(uid)
        assert len(summaries) == 2
        # Most recent first
        assert summaries[0]["conversation_id"] == "conv_new"


# ─── All State Types Tests ──────────────────────────────────────────────────


class TestAllStateTypes:
    """Verify every recognized state type can be saved and loaded."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("state_type", sorted(STATE_TYPES))
    async def test_roundtrip_each_type(self, state_type: str):
        svc = AIStatePersistenceService(async_session_factory)
        uid = _uid()

        data = {
            "state_type": state_type,
            "test_key": "test_value",
            "nested": {"a": 1, "b": [2, 3]},
        }

        saved_id = await svc.save_state(uid, state_type, data)
        assert saved_id is not None

        loaded = await svc.load_state(uid, state_type)
        assert loaded is not None
        assert loaded["test_key"] == "test_value"
        assert loaded["nested"]["a"] == 1
