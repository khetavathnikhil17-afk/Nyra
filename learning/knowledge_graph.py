from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import (
    Confidence,
    KnowledgeEdge,
    KnowledgeNode,
    KnowledgeType,
    RelationType,
)

logger = logging.getLogger("nyra.learning.knowledge_graph")


class InMemoryKnowledgeGraph:
    """In-memory knowledge graph with adjacency list storage."""

    def __init__(self) -> None:
        self._nodes: Dict[str, KnowledgeNode] = {}
        self._edges: Dict[str, KnowledgeEdge] = {}
        self._adjacency: Dict[str, List[str]] = defaultdict(list)
        self._user_index: Dict[str, List[str]] = defaultdict(list)
        self._type_index: Dict[str, List[str]] = defaultdict(list)

    async def add_node(self, node: KnowledgeNode) -> str:
        self._nodes[node.id] = node
        self._user_index[node.user_id].append(node.id)
        type_key = f"{node.user_id}:{node.knowledge_type.value}"
        self._type_index[type_key].append(node.id)
        logger.debug("Added node %s (user=%s, type=%s)", node.id, node.user_id, node.knowledge_type.value)
        return node.id

    async def get_node(self, node_id: str) -> Optional[KnowledgeNode]:
        return self._nodes.get(node_id)

    async def update_node(self, node: KnowledgeNode) -> bool:
        if node.id not in self._nodes:
            return False
        node.updated_at = datetime.now(timezone.utc)
        self._nodes[node.id] = node
        return True

    async def delete_node(self, node_id: str) -> bool:
        if node_id not in self._nodes:
            return False
        node = self._nodes[node_id]
        node.is_active = False
        node.updated_at = datetime.now(timezone.utc)
        return True

    async def query_nodes(
        self,
        user_id: str,
        knowledge_type: Optional[KnowledgeType] = None,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        obj: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 100,
    ) -> List[KnowledgeNode]:
        candidate_ids = self._user_index.get(user_id, [])
        results: List[KnowledgeNode] = []
        for nid in candidate_ids:
            node = self._nodes.get(nid)
            if node is None or not node.is_active:
                continue
            if knowledge_type is not None and node.knowledge_type != knowledge_type:
                continue
            if subject and subject.lower() not in node.subject.lower():
                continue
            if predicate and predicate.lower() not in node.predicate.lower():
                continue
            if obj and obj.lower() not in node.obj.lower():
                continue
            if tags and not any(t in node.tags for t in tags):
                continue
            results.append(node)
            if len(results) >= limit:
                break
        return results

    async def search_nodes(
        self, user_id: str, query: str, limit: int = 20
    ) -> List[KnowledgeNode]:
        query_lower = query.lower()
        candidate_ids = self._user_index.get(user_id, [])
        scored: List[tuple[float, KnowledgeNode]] = []
        for nid in candidate_ids:
            node = self._nodes.get(nid)
            if node is None or not node.is_active:
                continue
            searchable = f"{node.subject} {node.predicate} {node.obj} {' '.join(node.tags)}".lower()
            if query_lower in searchable:
                score = 1.0
                if query_lower in node.subject.lower():
                    score += 0.5
                if query_lower in node.obj.lower():
                    score += 0.3
                confidence_boost = {
                    Confidence.LOW: 0.0,
                    Confidence.MEDIUM: 0.1,
                    Confidence.HIGH: 0.2,
                    Confidence.VERY_HIGH: 0.3,
                }
                score += confidence_boost.get(node.confidence, 0.0)
                scored.append((score, node))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [node for _, node in scored[:limit]]

    async def add_edge(self, edge: KnowledgeEdge) -> str:
        self._edges[edge.id] = edge
        self._adjacency[edge.source_node_id].append(edge.id)
        if edge.source_node_id != edge.target_node_id:
            self._adjacency[edge.target_node_id].append(edge.id)
        logger.debug("Added edge %s: %s -> %s", edge.id, edge.source_node_id, edge.target_node_id)
        return edge.id

    async def get_edges(
        self, node_id: str, direction: str = "both"
    ) -> List[KnowledgeEdge]:
        edge_ids = self._adjacency.get(node_id, [])
        results: List[KnowledgeEdge] = []
        for eid in edge_ids:
            edge = self._edges.get(eid)
            if edge is None:
                continue
            if direction == "outgoing" and edge.source_node_id != node_id:
                continue
            if direction == "incoming" and edge.target_node_id != node_id:
                continue
            results.append(edge)
        return results

    async def get_related_nodes(
        self, node_id: str, relation: Optional[RelationType] = None, limit: int = 50
    ) -> List[KnowledgeNode]:
        edges = await self.get_edges(node_id, direction="both")
        related_ids: List[str] = []
        for edge in edges:
            if relation is not None and edge.relation != relation:
                continue
            other_id = edge.target_node_id if edge.source_node_id == node_id else edge.source_node_id
            related_ids.append(other_id)
        results: List[KnowledgeNode] = []
        for rid in related_ids[:limit]:
            node = self._nodes.get(rid)
            if node is not None and node.is_active:
                results.append(node)
        return results

    async def get_facts_for_entity(
        self, user_id: str, entity: str, limit: int = 50
    ) -> List[KnowledgeNode]:
        all_facts = await self.query_nodes(
            user_id=user_id,
            limit=limit,
        )
        entity_lower = entity.lower()
        return [
            f for f in all_facts
            if entity_lower in f.subject.lower() or entity_lower in f.obj.lower()
        ]

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        node_ids = self._user_index.get(user_id, [])
        active = [self._nodes[nid] for nid in node_ids if nid in self._nodes and self._nodes[nid].is_active]
        type_counts: Dict[str, int] = defaultdict(int)
        for node in active:
            type_counts[node.knowledge_type.value] += 1
        total_edges = sum(
            1 for e in self._edges.values()
            if e.source_node_id in {nid for nid in node_ids}
        )
        return {
            "user_id": user_id,
            "total_nodes": len(active),
            "total_edges": total_edges,
            "type_distribution": dict(type_counts),
        }

    async def get_all_user_nodes(self, user_id: str) -> List[KnowledgeNode]:
        node_ids = self._user_index.get(user_id, [])
        return [
            self._nodes[nid]
            for nid in node_ids
            if nid in self._nodes and self._nodes[nid].is_active
        ]

    async def compact(self, user_id: str) -> Dict[str, Any]:
        """Merge duplicate facts for a user."""
        nodes = await self.get_all_user_nodes(user_id)
        merged_count = 0
        seen: Dict[str, KnowledgeNode] = {}
        for node in nodes:
            key = f"{node.subject.lower()}:{node.predicate.lower()}:{node.obj.lower()}"
            if key in seen:
                existing = seen[key]
                if node.confidence.value > existing.confidence.value:
                    existing.confidence = node.confidence
                    existing.updated_at = datetime.now(timezone.utc)
                    existing.access_count += node.access_count
                node.is_active = False
                merged_count += 1
            else:
                seen[key] = node
        return {"merged": merged_count, "remaining": len(seen)}
