"""
Memory Graph — Links together related entities in a connected graph.

Links:
- Memories
- Timeline events
- Relationship changes
- Emotions
- Preferences
- Goals
- People
- Projects
- Topics

Creates a connected graph rather than isolated records.
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Dict, List, Optional, Set

from brain.exceptions import ReflectionError
from brain.interfaces import (
    ConversationAnalysis,
    MemoryLink,
    RelationshipMetrics,
    TimelineEvent,
)

logger = logging.getLogger("nyra.brain.memory_graph")


class MemoryGraphEngine:
    """Creates and manages a connected graph of memories, events, and relationships."""

    def __init__(self) -> None:
        self._links: Dict[str, List[MemoryLink]] = {}
        self._entity_index: Dict[str, Set[str]] = {}
        self._link_index: Dict[str, MemoryLink] = {}

    async def link_entities(
        self,
        user_id: str,
        source_id: str,
        target_id: str,
        link_type: str,
        strength: float = 0.5,
    ) -> MemoryLink:
        """Create a link between two entities."""
        link = MemoryLink(
            source_id=source_id,
            target_id=target_id,
            link_type=link_type,
            strength=strength,
            created_at=str(time.time()),
        )

        self._links.setdefault(user_id, []).append(link)

        link_id = self._generate_link_id(source_id, target_id, link_type)
        self._link_index[link_id] = link

        self._entity_index.setdefault(source_id, set()).add(target_id)
        self._entity_index.setdefault(target_id, set()).add(source_id)

        logger.debug(
            "Memory link created: %s -> %s (%s, strength=%.2f)",
            source_id,
            target_id,
            link_type,
            strength,
        )

        return link

    async def get_related(
        self,
        entity_id: str,
        max_depth: int = 2,
    ) -> List[str]:
        """Get entities related to a given entity within a depth."""
        visited: Set[str] = set()
        current_level = {entity_id}
        result: List[str] = []

        for depth in range(max_depth):
            next_level: Set[str] = set()
            for entity in current_level:
                related = self._entity_index.get(entity, set())
                for rel in related:
                    if rel not in visited:
                        next_level.add(rel)
                        result.append(rel)
            visited.update(current_level)
            current_level = next_level
            if not current_level:
                break

        return result

    async def build_graph(self, user_id: str) -> Dict[str, Any]:
        """Build a graph representation of all linked entities for a user."""
        links = self._links.get(user_id, [])
        nodes: Set[str] = set()
        edges: List[Dict[str, Any]] = []

        for link in links:
            nodes.add(link.source_id)
            nodes.add(link.target_id)
            edges.append({
                "source": link.source_id,
                "target": link.target_id,
                "type": link.link_type,
                "strength": link.strength,
            })

        return {
            "nodes": list(nodes),
            "edges": edges,
            "node_count": len(nodes),
            "edge_count": len(edges),
        }

    async def auto_link_conversation(
        self,
        user_id: str,
        analysis: ConversationAnalysis,
        memory_ids: List[str],
        event_ids: List[str],
    ) -> List[MemoryLink]:
        """Automatically create links between entities in a conversation."""
        links: List[MemoryLink] = []

        for mem_id in memory_ids:
            for entity in analysis.entities:
                target_id = f"entity:{entity}"
                link = await self.link_entities(
                    user_id=user_id,
                    source_id=mem_id,
                    target_id=target_id,
                    link_type="mentions",
                    strength=0.5,
                )
                links.append(link)

        for i, entity in enumerate(analysis.entities):
            target_id = f"entity:{entity}"
            for topic in analysis.topics:
                topic_id = f"topic:{topic}"
                link = await self.link_entities(
                    user_id=user_id,
                    source_id=target_id,
                    target_id=topic_id,
                    link_type="connected_to",
                    strength=0.3 + i * 0.05,
                )
                links.append(link)

        for mem_id in memory_ids:
            for event_id in event_ids:
                link = await self.link_entities(
                    user_id=user_id,
                    source_id=mem_id,
                    target_id=event_id,
                    link_type="timeline_event",
                    strength=0.6,
                )
                links.append(link)

        return links

    async def clear_user_graph(self, user_id: str) -> None:
        """Clear all graph data for a user."""
        self._links.pop(user_id, None)
        self._entity_index.clear()

    def _generate_link_id(
        self, source_id: str, target_id: str, link_type: str
    ) -> str:
        """Generate a unique ID for a link."""
        raw = f"{source_id}:{target_id}:{link_type}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]