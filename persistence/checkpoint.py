"""
AI State Persistence — Automatic Checkpoint Manager.

Coordinates checkpointing across all AI subsystems.
Saves complete state snapshots periodically or on demand.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from persistence.service import AIStatePersistenceService

logger = logging.getLogger("nyra.persistence.checkpoint")


class AICheckpointManager:
    """
    Manages automatic and manual checkpoints for all AI state.

    Wraps persistence service with higher-level operations:
    - Auto-checkpoint after each pipeline run
    - Manual checkpoint on demand
    - Periodic background checkpoints
    - Checkpoint history and rollback
    """

    def __init__(
        self,
        persistence: AIStatePersistenceService,
        *,
        auto_checkpoint_enabled: bool = True,
        checkpoint_interval_seconds: float = 300.0,
    ) -> None:
        self._persistence = persistence
        self._auto_checkpoint = auto_checkpoint_enabled
        self._interval = checkpoint_interval_seconds
        self._last_checkpoint: Dict[str, float] = {}
        self._checkpoint_count = 0

    @property
    def auto_checkpoint_enabled(self) -> bool:
        return self._auto_checkpoint

    def should_checkpoint(self, user_id: str) -> bool:
        """Check if enough time has passed since the last checkpoint."""
        if not self._auto_checkpoint:
            return False
        last = self._last_checkpoint.get(user_id, 0.0)
        return (time.time() - last) >= self._interval

    async def checkpoint_from_engines(
        self,
        user_id: str,
        *,
        emotion_engine: Any = None,
        personality_engine: Any = None,
        learning_engine: Any = None,
        memory_manager: Any = None,
        reflection_result: Any = None,
        working_memory: Optional[Dict[str, Any]] = None,
        conversation_summary: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create a checkpoint from live engine state.

        Collects serialized state from each engine and persists it.
        Returns the checkpoint_id.
        """
        import uuid
        checkpoint_id = str(uuid.uuid4())
        saved_count = 0

        # 1. Emotion state
        if emotion_engine is not None:
            try:
                emotion_data = emotion_engine.to_dict(user_id)
                await self._persistence.save_state(
                    user_id, "emotion_snapshot", emotion_data,
                    checkpoint_id=checkpoint_id,
                )
                saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint emotion state: %s", exc)

        # 2. Personality traits and adaptation
        if personality_engine is not None:
            try:
                # Traits
                traits = {}
                if hasattr(personality_engine, "_traits"):
                    traits = personality_engine._traits.get_all()
                elif hasattr(personality_engine, "traits"):
                    tm = personality_engine.traits
                    if hasattr(tm, "get_all"):
                        traits = tm.get_all()
                await self._persistence.save_state(
                    user_id, "personality_traits", traits,
                    checkpoint_id=checkpoint_id,
                )
                saved_count += 1

                # Adaptation profile
                if hasattr(personality_engine, "adaptation"):
                    adapt_data = personality_engine.adaptation.to_dict(user_id)
                    await self._persistence.save_state(
                        user_id, "personality_adaptation", adapt_data,
                        checkpoint_id=checkpoint_id,
                    )
                    saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint personality state: %s", exc)

        # 3. Learning state and knowledge graph
        if learning_engine is not None:
            try:
                # Learning profile
                profile = await learning_engine.get_learning_profile(user_id)
                await self._persistence.save_state(
                    user_id, "learning_state", profile,
                    checkpoint_id=checkpoint_id,
                )
                saved_count += 1

                # Knowledge graph nodes
                if hasattr(learning_engine, "knowledge_graph"):
                    kg = learning_engine.knowledge_graph
                    if hasattr(kg, "_nodes"):
                        nodes_data = {
                            nid: {
                                "id": n.id,
                                "user_id": n.user_id,
                                "knowledge_type": n.knowledge_type.value,
                                "subject": n.subject,
                                "predicate": n.predicate,
                                "obj": n.obj,
                                "confidence": n.confidence.value,
                                "source": n.source.value,
                                "tags": n.tags,
                                "is_active": n.is_active,
                            }
                            for nid, n in kg._nodes.items()
                            if n.user_id == user_id and n.is_active
                        }
                        await self._persistence.save_state(
                            user_id, "knowledge_graph_node", nodes_data,
                            checkpoint_id=checkpoint_id,
                        )
                        saved_count += 1

                # Patterns
                patterns = await learning_engine.get_patterns(user_id)
                if patterns:
                    await self._persistence.save_state(
                        user_id, "learning_pattern",
                        {"patterns": patterns},
                        checkpoint_id=checkpoint_id,
                    )
                    saved_count += 1

                # Preferences
                prefs = await learning_engine.get_preferences(user_id)
                if prefs:
                    await self._persistence.save_state(
                        user_id, "learning_preference", prefs,
                        checkpoint_id=checkpoint_id,
                    )
                    saved_count += 1

                # Tool rankings
                rankings = await learning_engine.get_tool_rankings(user_id)
                if rankings:
                    await self._persistence.save_state(
                        user_id, "tool_performance",
                        {"rankings": rankings},
                        checkpoint_id=checkpoint_id,
                    )
                    saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint learning state: %s", exc)

        # 4. Memory metadata
        if memory_manager is not None:
            try:
                if hasattr(memory_manager, "_memory_cache"):
                    for mem in memory_manager._memory_cache.get(user_id, []):
                        await self._persistence.save_memory_metadata(
                            user_id=user_id,
                            memory_id=mem.id,
                            content=mem.content,
                            memory_type=mem.memory_type.value,
                            importance=mem.importance,
                            confidence=mem.confidence,
                            category=mem.category,
                            tags=mem.tags,
                            source=mem.source.value,
                            expiry_policy=mem.expiry_policy.value,
                            metadata=mem.metadata,
                        )
                        saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint memory metadata: %s", exc)

        # 5. Reflection result (last N)
        if reflection_result is not None:
            try:
                from dataclasses import asdict
                ref_data = asdict(reflection_result)
                await self._persistence.save_state(
                    user_id, "reflection_result", ref_data,
                    checkpoint_id=checkpoint_id,
                )
                saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint reflection: %s", exc)

        # 6. Working memory
        if working_memory is not None:
            try:
                await self._persistence.save_state(
                    user_id, "working_memory", working_memory,
                    checkpoint_id=checkpoint_id,
                )
                saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint working memory: %s", exc)

        # 7. Conversation summary
        if conversation_summary is not None:
            try:
                await self._persistence.save_conversation_summary(
                    user_id=user_id,
                    conversation_id=conversation_summary.get("conversation_id", ""),
                    summary=conversation_summary.get("summary", ""),
                    key_topics=conversation_summary.get("key_topics"),
                    emotional_arc=conversation_summary.get("emotional_arc", "neutral"),
                    relationship_impact=conversation_summary.get("relationship_impact", 0.0),
                    importance_score=conversation_summary.get("importance_score", 0.0),
                    message_count=conversation_summary.get("message_count", 0),
                    duration_seconds=conversation_summary.get("duration_seconds", 0.0),
                )
                saved_count += 1
            except Exception as exc:
                logger.warning("Failed to checkpoint conversation summary: %s", exc)

        self._last_checkpoint[user_id] = time.time()
        self._checkpoint_count += 1

        logger.info(
            "Checkpoint %s for user=%s: %d items saved",
            checkpoint_id[:8], user_id, saved_count,
        )
        return checkpoint_id

    async def restore_to_engines(
        self,
        user_id: str,
        *,
        emotion_engine: Any = None,
        personality_engine: Any = None,
        learning_engine: Any = None,
        memory_manager: Any = None,
    ) -> Dict[str, bool]:
        """
        Restore state from persistence into live engines.

        Returns a dict mapping subsystem -> success status.
        """
        results: Dict[str, bool] = {}

        # 1. Emotion state
        if emotion_engine is not None:
            try:
                data = await self._persistence.load_state(user_id, "emotion_snapshot")
                if data:
                    emotion_engine.from_dict(user_id, data)
                    results["emotion"] = True
                else:
                    results["emotion"] = False
            except Exception as exc:
                logger.warning("Failed to restore emotion state: %s", exc)
                results["emotion"] = False

        # 2. Personality traits and adaptation
        if personality_engine is not None:
            try:
                traits_data = await self._persistence.load_state(user_id, "personality_traits")
                if traits_data and hasattr(personality_engine, "_traits"):
                    for name, value in traits_data.items():
                        personality_engine._traits.set(name, value)

                adapt_data = await self._persistence.load_state(user_id, "personality_adaptation")
                if adapt_data and hasattr(personality_engine, "adaptation"):
                    personality_engine.adaptation.from_dict(adapt_data)

                results["personality"] = True
            except Exception as exc:
                logger.warning("Failed to restore personality state: %s", exc)
                results["personality"] = False

        # 3. Learning state
        if learning_engine is not None:
            try:
                # Restore knowledge graph nodes
                kg_data = await self._persistence.load_state(user_id, "knowledge_graph_node")
                if kg_data and hasattr(learning_engine, "knowledge_graph"):
                    kg = learning_engine.knowledge_graph
                    from learning.interfaces import KnowledgeNode, KnowledgeType, Confidence, LearningSource
                    for nid, ndata in kg_data.items():
                        node = KnowledgeNode(
                            id=ndata["id"],
                            user_id=ndata["user_id"],
                            knowledge_type=KnowledgeType(ndata["knowledge_type"]),
                            subject=ndata["subject"],
                            predicate=ndata["predicate"],
                            obj=ndata["obj"],
                            confidence=Confidence(ndata["confidence"]),
                            source=LearningSource(ndata["source"]),
                            tags=ndata.get("tags", []),
                            is_active=ndata.get("is_active", True),
                        )
                        await kg.add_node(node)

                results["learning"] = True
            except Exception as exc:
                logger.warning("Failed to restore learning state: %s", exc)
                results["learning"] = False

        # 4. Memory metadata
        if memory_manager is not None:
            try:
                meta_list = await self._persistence.load_memory_metadata(user_id)
                if meta_list and hasattr(memory_manager, "_memory_cache"):
                    from memory.interfaces import MemoryRecord, MemoryType, MemorySource, ExpiryPolicy
                    for meta in meta_list:
                        record = MemoryRecord(
                            id=meta["memory_id"],
                            memory_type=MemoryType(meta["memory_type"]),
                            importance=meta["importance"],
                            confidence=meta["confidence"],
                            category=meta["category"],
                            tags=meta.get("tags", []),
                            source=MemorySource(meta["source"]),
                            expiry_policy=ExpiryPolicy(meta["expiry_policy"]),
                            user_id=user_id,
                        )
                        if user_id not in memory_manager._memory_cache:
                            memory_manager._memory_cache[user_id] = []
                        memory_manager._memory_cache[user_id].append(record)
                results["memory"] = True
            except Exception as exc:
                logger.warning("Failed to restore memory metadata: %s", exc)
                results["memory"] = False

        return results

    def get_stats(self) -> Dict[str, Any]:
        """Get checkpoint manager statistics."""
        return {
            "auto_checkpoint_enabled": self._auto_checkpoint,
            "checkpoint_interval_seconds": self._interval,
            "total_checkpoints": self._checkpoint_count,
            "last_checkpoint_times": dict(self._last_checkpoint),
        }
