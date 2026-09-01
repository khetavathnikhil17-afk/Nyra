from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

from .interfaces import Confidence, KnowledgeNode, KnowledgeType, LearningSource

logger = logging.getLogger("nyra.learning.preference_learning")


class InMemoryPreferenceTracker:
    """Learns and tracks user communication preferences."""

    def __init__(self, knowledge_graph: object) -> None:
        self._kg = knowledge_graph
        self._preferences: Dict[str, Dict[str, str]] = defaultdict(dict)

    async def learn_preference(
        self, user_id: str, category: str, preference: str, confidence: Confidence
    ) -> str:
        self._preferences[user_id][category] = preference
        node = KnowledgeNode(
            user_id=user_id,
            knowledge_type=KnowledgeType.PREFERENCE,
            subject="user",
            predicate=f"prefers_{category}",
            obj=preference,
            confidence=confidence,
            source=LearningSource.PATTERN_DETECTION,
            tags=["preference", category],
        )
        node_id = await self._kg.add_node(node)
        logger.info(
            "Learned preference for user %s: %s=%s", user_id, category, preference
        )
        return node_id

    async def get_preferences(
        self, user_id: str, category: Optional[str] = None
    ) -> Dict[str, Any]:
        if category:
            pref = self._preferences.get(user_id, {}).get(category)
            return {category: pref} if pref else {}
        return dict(self._preferences.get(user_id, {}))

    async def update_preference(
        self, user_id: str, category: str, preference: str
    ) -> bool:
        old = self._preferences.get(user_id, {}).get(category)
        self._preferences[user_id][category] = preference
        if old:
            nodes = await self._kg.query_nodes(
                user_id=user_id,
                knowledge_type=KnowledgeType.PREFERENCE,
                predicate=f"prefers_{category}",
            )
            for node in nodes:
                if node.obj == old:
                    node.is_active = False
                    await self._kg.update_node(node)
        node = KnowledgeNode(
            user_id=user_id,
            knowledge_type=KnowledgeType.PREFERENCE,
            subject="user",
            predicate=f"prefers_{category}",
            obj=preference,
            confidence=Confidence.HIGH,
            source=LearningSource.EXPLICIT_FEEDBACK,
            tags=["preference", category],
        )
        await self._kg.add_node(node)
        return True

    async def get_communication_style(self, user_id: str) -> Dict[str, Any]:
        prefs = self._preferences.get(user_id, {})
        return {
            "detail_level": prefs.get("detail_level", "moderate"),
            "tone": prefs.get("tone", "friendly"),
            "formality": prefs.get("formality", "casual"),
            "humor": prefs.get("humor", "light"),
            "proactiveness": prefs.get("proactiveness", "moderate"),
        }

    async def get_tool_preferences(self, user_id: str) -> Dict[str, Any]:
        prefs = self._preferences.get(user_id, {})
        tool_prefs = {k: v for k, v in prefs.items() if k.startswith("tool_")}
        return tool_prefs

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        prefs = self._preferences.get(user_id, {})
        return {
            "user_id": user_id,
            "total_preferences": len(prefs),
            "categories": list(prefs.keys()),
        }
