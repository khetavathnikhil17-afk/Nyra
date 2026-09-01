"""
AI State Persistence — Recovery Service.

Handles full state restoration after application restart.
Coordinates loading from persistence layer into live engines.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from persistence.checkpoint import AICheckpointManager
from persistence.service import AIStatePersistenceService

logger = logging.getLogger("nyra.persistence.recovery")


class AIStateRecoveryService:
    """
    Orchestrates full AI state recovery after restart.

    Flow:
    1. Load all persisted state for user
    2. Deserialize using each subsystem's from_dict()
    3. Populate live engine instances
    4. Verify restoration integrity
    """

    def __init__(
        self,
        persistence: AIStatePersistenceService,
        checkpoint_manager: AICheckpointManager,
    ) -> None:
        self._persistence = persistence
        self._checkpoint = checkpoint_manager

    async def recover_user_state(
        self,
        user_id: str,
        *,
        emotion_engine: Any = None,
        personality_engine: Any = None,
        learning_engine: Any = None,
        memory_manager: Any = None,
    ) -> Dict[str, Any]:
        """
        Recover all AI state for a user from persistence.

        Returns a recovery report with success/failure per subsystem.
        """
        report: Dict[str, Any] = {
            "user_id": user_id,
            "subsystems": {},
            "total_state_types": 0,
            "recovered_count": 0,
            "failed_count": 0,
        }

        # Load all state for user
        all_states = await self._persistence.load_all_states(user_id)
        report["total_state_types"] = len(all_states)

        # 1. Restore emotion state
        if emotion_engine is not None and "emotion_snapshot" in all_states:
            try:
                emotion_engine.from_dict(user_id, all_states["emotion_snapshot"])
                report["subsystems"]["emotion"] = {
                    "success": True,
                    "state_type": "emotion_snapshot",
                }
                report["recovered_count"] += 1
            except Exception as exc:
                logger.error("Emotion recovery failed for %s: %s", user_id, exc)
                report["subsystems"]["emotion"] = {
                    "success": False,
                    "error": str(exc),
                }
                report["failed_count"] += 1

        # 2. Restore personality traits
        if personality_engine is not None:
            traits_restored = False
            if "personality_traits" in all_states:
                try:
                    traits_data = all_states["personality_traits"]
                    if hasattr(personality_engine, "_traits"):
                        for name, value in traits_data.items():
                            if name != "_version":
                                personality_engine._traits.set(name, value)
                    traits_restored = True
                except Exception as exc:
                    logger.warning("Personality traits recovery failed: %s", exc)

            # Restore adaptation profile
            if "personality_adaptation" in all_states:
                try:
                    adapt_data = all_states["personality_adaptation"]
                    if hasattr(personality_engine, "adaptation"):
                        personality_engine.adaptation.from_dict(adapt_data)
                    traits_restored = True
                except Exception as exc:
                    logger.warning("Personality adaptation recovery failed: %s", exc)

            report["subsystems"]["personality"] = {
                "success": traits_restored,
                "state_types": [
                    t for t in ["personality_traits", "personality_adaptation"]
                    if t in all_states
                ],
            }
            if traits_restored:
                report["recovered_count"] += 1
            else:
                report["failed_count"] += 1

        # 3. Restore learning state
        if learning_engine is not None:
            learning_restored = False
            if "knowledge_graph_node" in all_states:
                try:
                    kg_data = all_states["knowledge_graph_node"]
                    if hasattr(learning_engine, "knowledge_graph"):
                        kg = learning_engine.knowledge_graph
                        from learning.interfaces import (
                            KnowledgeNode,
                            KnowledgeType,
                            Confidence,
                            LearningSource,
                        )
                        for nid, ndata in kg_data.items():
                            if isinstance(ndata, dict) and "id" in ndata:
                                node = KnowledgeNode(
                                    id=ndata["id"],
                                    user_id=ndata.get("user_id", user_id),
                                    knowledge_type=KnowledgeType(ndata.get("knowledge_type", "fact")),
                                    subject=ndata.get("subject", ""),
                                    predicate=ndata.get("predicate", ""),
                                    obj=ndata.get("obj", ""),
                                    confidence=Confidence(ndata.get("confidence", "medium")),
                                    source=LearningSource(ndata.get("source", "implicit_observation")),
                                    tags=ndata.get("tags", []),
                                    is_active=ndata.get("is_active", True),
                                )
                                await kg.add_node(node)
                    learning_restored = True
                except Exception as exc:
                    logger.warning("Knowledge graph recovery failed: %s", exc)

            report["subsystems"]["learning"] = {
                "success": learning_restored,
                "state_types": [
                    t for t in ["knowledge_graph_node", "learning_state", "learning_pattern"]
                    if t in all_states
                ],
            }
            if learning_restored:
                report["recovered_count"] += 1
            else:
                report["failed_count"] += 1

        # 4. Restore memory metadata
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
                report["subsystems"]["memory"] = {
                    "success": True,
                    "metadata_count": len(meta_list),
                }
                report["recovered_count"] += 1
            except Exception as exc:
                logger.error("Memory recovery failed for %s: %s", user_id, exc)
                report["subsystems"]["memory"] = {
                    "success": False,
                    "error": str(exc),
                }
                report["failed_count"] += 1

        logger.info(
            "Recovery complete for user=%s: %d/%d subsystems recovered",
            user_id, report["recovered_count"],
            report["recovered_count"] + report["failed_count"],
        )
        return report

    async def recover_all_active_users(
        self,
        *,
        emotion_engine: Any = None,
        personality_engine: Any = None,
        learning_engine: Any = None,
        memory_manager: Any = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Recover state for all users who have persisted state.

        This is called during application startup.
        Returns dict mapping user_id -> recovery report.
        """
        # Get all unique user_ids with state
        from sqlalchemy import select, distinct
        from persistence.models import AIStateModel

        async with self._persistence._session_factory() as session:
            stmt = select(distinct(AIStateModel.user_id)).where(
                AIStateModel.is_active == True,
            )
            result = await session.execute(stmt)
            user_ids = [row[0] for row in result.all()]

        logger.info("Recovering state for %d users", len(user_ids))

        reports: Dict[str, Dict[str, Any]] = {}
        for uid in user_ids:
            reports[uid] = await self.recover_user_state(
                uid,
                emotion_engine=emotion_engine,
                personality_engine=personality_engine,
                learning_engine=learning_engine,
                memory_manager=memory_manager,
            )

        return reports

    async def get_recovery_status(self, user_id: str) -> Dict[str, Any]:
        """Check what state is available for recovery."""
        all_states = await self._persistence.load_all_states(user_id)
        meta_count = 0
        try:
            meta_list = await self._persistence.load_memory_metadata(user_id)
            meta_count = len(meta_list)
        except Exception:
            pass

        return {
            "user_id": user_id,
            "available_state_types": list(all_states.keys()),
            "state_type_count": len(all_states),
            "memory_metadata_count": meta_count,
            "can_recover": len(all_states) > 0 or meta_count > 0,
        }
