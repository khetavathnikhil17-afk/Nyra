"""
Memory Intelligence Layer — Consolidator.

Merges duplicate memories, strengthens repeated ones,
and archives stale memories that no longer serve the user.
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Set, Tuple

from memory.interfaces import (
    ConsolidationAction,
    MemoryRecord,
    MemoryType,
)

logger = logging.getLogger("nyra.memory.consolidator")

# Thresholds
_SIMILARITY_THRESHOLD = 0.6
_STRENGTHEN_THRESHOLD = 2
_ARCHIVE_STALE_DAYS = 30


class MemoryConsolidator:
    """
    Consolidates memories to maintain a clean, useful memory store.

    Actions:
        - Merge: Combine semantically similar memories into one stronger record
        - Strengthen: Boost importance of frequently accessed memories
        - Archive: Mark stale, low-value memories for archival
        - Deduplicate: Remove exact or near-duplicate content
    """

    async def consolidate(
        self,
        memories: List[MemoryRecord],
    ) -> List[ConsolidationAction]:
        """
        Analyze a set of memories and produce consolidation actions.

        Args:
            memories: All memories for a user.

        Returns:
            List of consolidation actions to execute.
        """
        actions: List[ConsolidationAction] = []

        # Phase 1: Deduplicate exact/near-duplicate content
        dup_groups = self._find_duplicates(memories)
        for primary_id, secondary_ids in dup_groups.items():
            actions.append(ConsolidationAction(
                action_type="deduplicate",
                primary_id=primary_id,
                secondary_ids=secondary_ids,
                reasoning="Duplicate content detected",
            ))

        # Phase 2: Merge semantically similar memories
        merge_groups = self._find_similar(memories, exclude_ids=set(
            sid for sids in dup_groups.values() for sid in sids
        ))
        for primary_id, secondary_ids in merge_groups.items():
            primary = next((m for m in memories if m.id == primary_id), None)
            if primary:
                merged_content = self._merge_content(
                    primary,
                    [m for m in memories if m.id in secondary_ids],
                )
                actions.append(ConsolidationAction(
                    action_type="merge",
                    primary_id=primary_id,
                    secondary_ids=secondary_ids,
                    merged_content=merged_content,
                    new_importance=max(
                        primary.importance,
                        max(m.importance for m in memories if m.id in secondary_ids),
                    ),
                    reasoning="Semantically similar memories merged",
                ))

        # Phase 3: Strengthen frequently accessed memories
        for memory in memories:
            if memory.access_count >= _STRENGTHEN_THRESHOLD:
                boost = min(0.1, memory.access_count * 0.01)
                new_importance = min(100.0, memory.importance + boost * 100)
                if new_importance > memory.importance:
                    actions.append(ConsolidationAction(
                        action_type="strengthen",
                        primary_id=memory.id,
                        new_importance=new_importance,
                        reasoning=f"Accessed {memory.access_count} times",
                    ))

        # Phase 4: Archive stale memories
        now = time.time()
        for memory in memories:
            days_stale = (now - memory.last_accessed) / 86400
            if (
                days_stale > _ARCHIVE_STALE_DAYS
                and memory.importance < 40
                and memory.access_count < 2
            ):
                actions.append(ConsolidationAction(
                    action_type="archive",
                    primary_id=memory.id,
                    reasoning=f"Stale for {days_stale:.0f} days, importance={memory.importance:.0f}",
                ))

        logger.debug("Generated %d consolidation actions", len(actions))
        return actions

    # ----------------------------------------------------------
    # Duplicate detection
    # ----------------------------------------------------------

    def _find_duplicates(
        self,
        memories: List[MemoryRecord],
    ) -> Dict[str, List[str]]:
        """Find groups of near-duplicate memories."""
        groups: Dict[str, List[str]] = {}
        seen: Set[str] = set()

        for i, mem_a in enumerate(memories):
            if mem_a.id in seen:
                continue

            duplicates: List[str] = []
            for j, mem_b in enumerate(memories):
                if i >= j or mem_b.id in seen:
                    continue

                similarity = self._content_similarity(
                    mem_a.content, mem_b.content,
                )
                if similarity >= 0.9:
                    duplicates.append(mem_b.id)
                    seen.add(mem_b.id)

            if duplicates:
                groups[mem_a.id] = duplicates
                seen.add(mem_a.id)

        return groups

    # ----------------------------------------------------------
    # Similar memory detection
    # ----------------------------------------------------------

    def _find_similar(
        self,
        memories: List[MemoryRecord],
        exclude_ids: Optional[Set[str]] = None,
    ) -> Dict[str, List[str]]:
        """Find groups of semantically similar memories."""
        exclude = exclude_ids or set()
        groups: Dict[str, List[str]] = {}
        seen: Set[str] = set()

        for i, mem_a in enumerate(memories):
            if mem_a.id in seen or mem_a.id in exclude:
                continue

            similar: List[str] = []
            for j, mem_b in enumerate(memories):
                if i >= j or mem_b.id in seen or mem_b.id in exclude:
                    continue

                similarity = self._content_similarity(
                    mem_a.content, mem_b.content,
                )
                if similarity >= _SIMILARITY_THRESHOLD:
                    similar.append(mem_b.id)
                    seen.add(mem_b.id)

            if similar:
                groups[mem_a.id] = similar
                seen.add(mem_a.id)

        return groups

    # ----------------------------------------------------------
    # Content operations
    # ----------------------------------------------------------

    def _merge_content(
        self,
        primary: MemoryRecord,
        secondaries: List[MemoryRecord],
    ) -> str:
        """Merge content from multiple similar memories."""
        all_content = [primary.content] + [m.content for m in secondaries]
        # Deduplicate while preserving order
        seen: Set[str] = set()
        unique: List[str] = []
        for content in all_content:
            normalized = content.strip().lower()
            if normalized not in seen:
                seen.add(normalized)
                unique.append(content.strip())

        if len(unique) == 1:
            return unique[0]

        # Merge: primary first, then additional context
        merged = unique[0]
        for extra in unique[1:]:
            if extra.lower() not in merged.lower():
                merged = f"{merged}. {extra}"
        return merged

    @staticmethod
    def _content_similarity(text_a: str, text_b: str) -> float:
        """Compute word-level Jaccard similarity."""
        words_a = set(text_a.lower().split())
        words_b = set(text_b.lower().split())

        stop = {"i", "a", "an", "the", "is", "are", "was", "be", "it",
                "and", "or", "but", "to", "of", "in", "for", "on", "with"}
        words_a -= stop
        words_b -= stop

        if not words_a or not words_b:
            return 0.0

        intersection = words_a & words_b
        union = words_a | words_b
        return len(intersection) / len(union) if union else 0.0
