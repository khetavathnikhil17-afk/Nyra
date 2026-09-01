"""
AI State Persistence — Service Layer.

Provides save/load/delete operations for all AI state types.
Uses SQLAlchemy async sessions and reuses existing serialization.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from persistence.models import (
    AIMemoryMetadataModel,
    AIStateModel,
    ConversationSummaryModel,
)

logger = logging.getLogger("nyra.persistence.service")


# All recognized state types
STATE_TYPES = {
    "emotion_snapshot",
    "emotion_config",
    "personality_traits",
    "personality_adaptation",
    "personality_boundaries",
    "learning_state",
    "knowledge_graph_node",
    "knowledge_graph_edge",
    "learning_experience",
    "learning_pattern",
    "learning_preference",
    "tool_performance",
    "reflection_result",
    "working_memory",
    "conversation_summary",
}


class AIStatePersistenceService:
    """
    Service layer for AI state persistence.

    Handles serialization/deserialization, versioning,
    and database operations for all AI state types.
    """

    def __init__(self, session_factory: Any) -> None:
        """
        Args:
            session_factory: async_sessionmaker or callable returning AsyncSession.
        """
        self._session_factory = session_factory

    # ----------------------------------------------------------
    # Core state operations
    # ----------------------------------------------------------

    async def save_state(
        self,
        user_id: str,
        state_type: str,
        data: Dict[str, Any],
        *,
        checkpoint_id: Optional[str] = None,
    ) -> str:
        """
        Save or update AI state for a user.

        If an active record exists for (user_id, state_type), it is updated.
        Otherwise, a new record is created.

        Returns the state record ID.
        """
        if state_type not in STATE_TYPES:
            raise ValueError(f"Unknown state_type: {state_type}")

        async with self._session_factory() as session:
            # Find existing active record
            stmt = select(AIStateModel).where(
                AIStateModel.user_id == user_id,
                AIStateModel.state_type == state_type,
                AIStateModel.is_active == True,
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                existing.data_json = data
                existing.version += 1
                existing.updated_at = datetime.now(timezone.utc)
                if checkpoint_id:
                    existing.checkpoint_id = checkpoint_id
                state_id = existing.id
            else:
                record = AIStateModel(
                    user_id=user_id,
                    state_type=state_type,
                    data_json=data,
                    checkpoint_id=checkpoint_id,
                )
                session.add(record)
                await session.flush()
                state_id = record.id

            await session.commit()
            logger.debug(
                "Saved state %s for user=%s type=%s v=%d",
                state_id[:8], user_id, state_type,
                (existing.version if existing else 1),
            )
            return state_id

    async def load_state(
        self,
        user_id: str,
        state_type: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Load the latest active AI state for a user.

        Returns the data dict, or None if no state exists.
        """
        async with self._session_factory() as session:
            stmt = (
                select(AIStateModel)
                .where(
                    AIStateModel.user_id == user_id,
                    AIStateModel.state_type == state_type,
                    AIStateModel.is_active == True,
                )
                .order_by(AIStateModel.version.desc())
                .limit(1)
            )
            result = await session.execute(stmt)
            record = result.scalar_one_or_none()
            if record is None:
                return None
            return record.data_json

    async def load_all_states(
        self,
        user_id: str,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Load all active AI state types for a user.

        Returns dict mapping state_type -> data.
        """
        async with self._session_factory() as session:
            stmt = select(AIStateModel).where(
                AIStateModel.user_id == user_id,
                AIStateModel.is_active == True,
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            states: Dict[str, Dict[str, Any]] = {}
            # Keep only the latest version per state_type
            for record in records:
                key = record.state_type
                if key not in states or record.version > states[key].get("_version", 0):
                    data = dict(record.data_json) if record.data_json else {}
                    data["_version"] = record.version
                    states[key] = data
            return states

    async def delete_state(
        self,
        user_id: str,
        state_type: Optional[str] = None,
    ) -> int:
        """
        Soft-delete AI state records.

        If state_type is provided, deletes only that type.
        Otherwise, deletes all state for the user.

        Returns the number of records deleted.
        """
        async with self._session_factory() as session:
            conditions = [
                AIStateModel.user_id == user_id,
                AIStateModel.is_active == True,
            ]
            if state_type:
                conditions.append(AIStateModel.state_type == state_type)

            stmt = (
                update(AIStateModel)
                .where(*conditions)
                .values(is_active=False, updated_at=datetime.now(timezone.utc))
            )
            result = await session.execute(stmt)
            await session.commit()
            count = result.rowcount
            logger.debug(
                "Soft-deleted %d state records for user=%s type=%s",
                count, user_id, state_type or "*",
            )
            return count

    # ----------------------------------------------------------
    # Checkpoint operations
    # ----------------------------------------------------------

    async def create_checkpoint(
        self,
        user_id: str,
        states: Dict[str, Dict[str, Any]],
    ) -> str:
        """
        Create a named checkpoint with all provided states.

        A checkpoint is a tagged version of all state at a point in time.
        Returns the checkpoint_id.
        """
        import uuid
        checkpoint_id = str(uuid.uuid4())

        for state_type, data in states.items():
            await self.save_state(
                user_id, state_type, data,
                checkpoint_id=checkpoint_id,
            )

        logger.info(
            "Created checkpoint %s for user=%s (%d state types)",
            checkpoint_id[:8], user_id, len(states),
        )
        return checkpoint_id

    async def restore_checkpoint(
        self,
        user_id: str,
        checkpoint_id: str,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Restore all state from a specific checkpoint.

        Returns dict mapping state_type -> data.
        """
        async with self._session_factory() as session:
            stmt = select(AIStateModel).where(
                AIStateModel.user_id == user_id,
                AIStateModel.checkpoint_id == checkpoint_id,
                AIStateModel.is_active == True,
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            states: Dict[str, Dict[str, Any]] = {}
            for record in records:
                states[record.state_type] = record.data_json or {}
            return states

    # ----------------------------------------------------------
    # Memory metadata operations
    # ----------------------------------------------------------

    async def save_memory_metadata(
        self,
        user_id: str,
        memory_id: str,
        content: str,
        *,
        memory_type: str = "short_term",
        importance: float = 0.0,
        confidence: float = 1.0,
        category: str = "general",
        tags: Optional[List[str]] = None,
        source: str = "user_message",
        expiry_policy: str = "gradual",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Save or update memory metadata."""
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        async with self._session_factory() as session:
            stmt = select(AIMemoryMetadataModel).where(
                AIMemoryMetadataModel.user_id == user_id,
                AIMemoryMetadataModel.memory_id == memory_id,
                AIMemoryMetadataModel.is_active == True,
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                existing.content_hash = content_hash
                existing.importance = importance
                existing.confidence = confidence
                existing.category = category
                existing.tags_json = tags
                existing.source = source
                existing.expiry_policy = expiry_policy
                existing.metadata_json = metadata
                existing.updated_at = datetime.now(timezone.utc)
                record_id = existing.id
            else:
                record = AIMemoryMetadataModel(
                    user_id=user_id,
                    memory_id=memory_id,
                    memory_type=memory_type,
                    content_hash=content_hash,
                    importance=importance,
                    confidence=confidence,
                    category=category,
                    tags_json=tags,
                    source=source,
                    expiry_policy=expiry_policy,
                    metadata_json=metadata,
                )
                session.add(record)
                await session.flush()
                record_id = record.id

            await session.commit()
            return record_id

    async def load_memory_metadata(
        self,
        user_id: str,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Load all active memory metadata for a user."""
        async with self._session_factory() as session:
            stmt = (
                select(AIMemoryMetadataModel)
                .where(
                    AIMemoryMetadataModel.user_id == user_id,
                    AIMemoryMetadataModel.is_active == True,
                )
                .order_by(AIMemoryMetadataModel.importance.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            return [
                {
                    "id": r.id,
                    "memory_id": r.memory_id,
                    "memory_type": r.memory_type,
                    "importance": r.importance,
                    "confidence": r.confidence,
                    "category": r.category,
                    "tags": r.tags_json or [],
                    "source": r.source,
                    "expiry_policy": r.expiry_policy,
                    "access_count": r.access_count,
                    "decay_score": r.decay_score,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in records
            ]

    # ----------------------------------------------------------
    # Conversation summary operations
    # ----------------------------------------------------------

    async def save_conversation_summary(
        self,
        user_id: str,
        conversation_id: str,
        summary: str,
        *,
        key_topics: Optional[List[str]] = None,
        emotional_arc: str = "neutral",
        relationship_impact: float = 0.0,
        importance_score: float = 0.0,
        message_count: int = 0,
        duration_seconds: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Save a conversation summary."""
        async with self._session_factory() as session:
            record = ConversationSummaryModel(
                user_id=user_id,
                conversation_id=conversation_id,
                summary=summary,
                key_topics_json=key_topics,
                emotional_arc=emotional_arc,
                relationship_impact=relationship_impact,
                importance_score=importance_score,
                message_count=message_count,
                duration_seconds=duration_seconds,
                metadata_json=metadata,
            )
            session.add(record)
            await session.flush()
            record_id = record.id
            await session.commit()
            return record_id

    async def load_conversation_summaries(
        self,
        user_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Load recent conversation summaries for a user."""
        async with self._session_factory() as session:
            stmt = (
                select(ConversationSummaryModel)
                .where(ConversationSummaryModel.user_id == user_id)
                .order_by(ConversationSummaryModel.created_at.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            return [
                {
                    "id": r.id,
                    "conversation_id": r.conversation_id,
                    "summary": r.summary,
                    "key_topics": r.key_topics_json or [],
                    "emotional_arc": r.emotional_arc,
                    "relationship_impact": r.relationship_impact,
                    "importance_score": r.importance_score,
                    "message_count": r.message_count,
                    "duration_seconds": r.duration_seconds,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in records
            ]

    # ----------------------------------------------------------
    # Stats
    # ----------------------------------------------------------

    async def get_user_state_summary(self, user_id: str) -> Dict[str, Any]:
        """Get a summary of all persisted state for a user."""
        async with self._session_factory() as session:
            stmt = select(AIStateModel).where(
                AIStateModel.user_id == user_id,
                AIStateModel.is_active == True,
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            type_counts: Dict[str, int] = {}
            for record in records:
                type_counts[record.state_type] = type_counts.get(record.state_type, 0) + 1

            return {
                "user_id": user_id,
                "total_state_records": len(records),
                "state_types": type_counts,
                "latest_checkpoint": records[0].checkpoint_id if records else None,
            }
