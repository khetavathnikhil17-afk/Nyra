"""
AI State Persistence — SQLAlchemy Models.

Single-table design with state_type discriminator for all AI state.
Separate tables for conversation summaries and memory metadata.

Each row stores serialized state as JSON, reusing existing
to_dict()/from_dict() methods from each subsystem.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database.engine import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ===========================================================
# Main AI State (single table, all state types)
# ===========================================================


class AIStateModel(Base):
    """
    Universal AI state storage.

    Uses a state_type discriminator to distinguish between:
    - emotion_snapshot: EmotionSnapshot + MoodState + RelationshipEmotionState
    - emotion_config: AffectiveConfig parameters
    - personality_traits: TraitManager trait values
    - personality_adaptation: AdaptationProfile
    - personality_boundaries: active boundary rules
    - learning_state: LearningState counters
    - knowledge_graph_node: KnowledgeNode
    - knowledge_graph_edge: KnowledgeEdge
    - learning_experience: LearningExperience
    - learning_pattern: UserPattern
    - learning_preference: user preferences
    - tool_performance: ToolPerformance
    - reflection_result: ReflectionResult
    - working_memory: working memory cache
    - conversation_summary: conversation summary

    The data_json column holds the full serialized state via
    each subsystem's existing to_dict()/from_dict() methods.
    """
    __tablename__ = "ai_state"
    __table_args__ = (
        Index("ix_ai_state_user_type", "user_id", "state_type"),
        Index("ix_ai_state_user_type_active", "user_id", "state_type", "is_active"),
        Index("ix_ai_state_checkpoint", "checkpoint_id"),
        Index("ix_ai_state_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    state_type: Mapped[str] = mapped_column(String(50))
    data_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    checkpoint_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow,
    )


# ===========================================================
# Memory Metadata (long-term memory metadata)
# ===========================================================


class AIMemoryMetadataModel(Base):
    """
    Metadata for long-term memory records.

    Stores importance scores, access patterns, decay state,
    and lifecycle metadata alongside the actual memory content
    (which lives in the memory backend).
    """
    __tablename__ = "ai_memory_metadata"
    __table_args__ = (
        Index("ix_ai_mem_meta_user_importance", "user_id", "importance"),
        Index("ix_ai_mem_meta_user_category", "user_id", "category"),
        Index("ix_ai_mem_meta_user_accessed", "user_id", "last_accessed"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    memory_id: Mapped[str] = mapped_column(String(50), index=True)
    memory_type: Mapped[str] = mapped_column(String(30))
    content_hash: Mapped[str] = mapped_column(String(64))
    importance: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    category: Mapped[str] = mapped_column(String(50), default="general")
    tags_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="user_message")
    expiry_policy: Mapped[str] = mapped_column(String(20), default="gradual")
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    last_accessed: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    decay_score: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow,
    )


# ===========================================================
# Conversation Summary (per-conversation summaries)
# ===========================================================


class ConversationSummaryModel(Base):
    """
    AI-generated conversation summaries.

    Stores the summary, key topics, emotional arc, and
    relationship impact for each significant conversation.
    """
    __tablename__ = "ai_conversation_summaries"
    __table_args__ = (
        Index("ix_ai_conv_sum_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    conversation_id: Mapped[str] = mapped_column(String(36), index=True)
    summary: Mapped[str] = mapped_column(Text)
    key_topics_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    emotional_arc: Mapped[str] = mapped_column(String(100), default="neutral")
    relationship_impact: Mapped[float] = mapped_column(Float, default=0.0)
    importance_score: Mapped[float] = mapped_column(Float, default=0.0)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
