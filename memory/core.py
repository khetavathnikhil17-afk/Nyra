"""
Nyra Memory — Unified memory management layer.

Handles short-term, long-term, and episodic memory.
Wraps the hybrid retriever, scorer, consolidator, and forgetter
into a single MemoryManager interface.
"""
import logging
from typing import Any, Dict, List, Optional

from memory.retriever import HybridRetriever
from memory.scorer import MemoryScorer
from memory.consolidator import MemoryConsolidator
from memory.forgetting import MemoryForgetter
from memory.embedding import EmbeddingService
from memory.interfaces import (
    MemoryRecord,
    MemoryType,
    ImportanceLevel,
    ExpiryPolicy,
    MemorySource,
    RetrievalQuery,
    RetrievalResult,
)

logger = logging.getLogger("nyra.memory")


class MemoryManager:
    """
    Unified memory manager for Nyra.

    Coordinates all memory subsystems:
    - HybridRetriever: semantic + keyword memory retrieval
    - MemoryScorer: importance scoring for new memories
    - MemoryConsolidator: deduplication, merging, strengthening, archival
    - MemoryForgetter: automatic forgetting of stale memories
    - EmbeddingService: vector embeddings for semantic search
    """

    def __init__(
        self,
        *,
        retriever: Optional[HybridRetriever] = None,
        scorer: Optional[MemoryScorer] = None,
        consolidator: Optional[MemoryConsolidator] = None,
        forgetter: Optional[MemoryForgetter] = None,
        embedding_service: Optional[EmbeddingService] = None,
    ) -> None:
        self._retriever = retriever or HybridRetriever()
        self._scorer = scorer or MemoryScorer()
        self._consolidator = consolidator or MemoryConsolidator()
        self._forgetter = forgetter or MemoryForgetter()
        self._embedding = embedding_service or EmbeddingService()
        self._memory_cache: Dict[str, List[MemoryRecord]] = {}
        self._ready = False

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def initialize(self) -> None:
        """Initialize the memory manager."""
        if self._embedding and not self._embedding.is_fitted:
            await self._embedding.initialize()
        self._ready = True
        logger.info("MemoryManager initialized")

    async def shutdown(self) -> None:
        """Shut down the memory manager."""
        self._ready = False
        logger.info("MemoryManager shut down")

    @property
    def is_ready(self) -> bool:
        return self._ready

    # ----------------------------------------------------------
    # Core operations
    # ----------------------------------------------------------

    async def add(
        self,
        content: str,
        user_id: str,
        *,
        memory_type: MemoryType = MemoryType.LONG_TERM,
        importance: float = 50.0,
        confidence: float = 1.0,
        category: str = "general",
        tags: Optional[List[str]] = None,
        source: MemorySource = MemorySource.USER_MESSAGE,
        expiry_policy: ExpiryPolicy = ExpiryPolicy.GRADUAL,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Add a new memory record for a user."""
        import time, uuid

        now = time.time()
        record = MemoryRecord(
            id=str(uuid.uuid4()),
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            importance=importance,
            confidence=confidence,
            category=category,
            tags=tags or [],
            source=source,
            expiry_policy=expiry_policy,
            metadata=metadata or {},
            created_at=now,
            last_accessed=now,
            access_count=0,
        )

        self._memory_cache.setdefault(user_id, []).append(record)
        logger.debug("Memory added for user=%s: %s", user_id, record.id[:8])
        return record.id

    async def retrieve(
        self,
        query: str,
        user_id: str,
        *,
        limit: int = 10,
        min_importance: float = 0.0,
        memory_types: Optional[List[MemoryType]] = None,
        tags: Optional[List[str]] = None,
    ) -> RetrievalResult:
        """Retrieve relevant memories for a user."""
        records = self._memory_cache.get(user_id, [])
        query_obj = RetrievalQuery(
            query=query,
            user_id=user_id,
            max_results=limit,
            min_importance=min_importance,
            memory_types=memory_types,
            tags=tags,
        )
        result = await self._retriever.retrieve(query_obj, candidate_memories=records)
        return result

    async def get_all(self, user_id: str) -> List[MemoryRecord]:
        """Get all memories for a user."""
        return self._memory_cache.get(user_id, [])

    async def delete(
        self,
        user_id: str,
        memory_id: Optional[str] = None,
    ) -> int:
        """Delete memories for a user. If memory_id is provided, delete only that memory."""
        if memory_id:
            records = self._memory_cache.get(user_id, [])
            self._memory_cache[user_id] = [
                r for r in records if r.id != memory_id
            ]
            return 1

        self._memory_cache.pop(user_id, None)
        return 0

    # ----------------------------------------------------------
    # Scoring
    # ----------------------------------------------------------

    async def score(
        self,
        content: str,
        user_id: str,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Score the importance of a memory."""
        return await self._scorer.score(content, context or {})

    # ----------------------------------------------------------
    # Consolidation
    # ----------------------------------------------------------

    async def consolidate(self, user_id: str) -> List[Any]:
        """Consolidate memories for a user (deduplicate, merge, strengthen, archive)."""
        records = self._memory_cache.get(user_id, [])
        if not records:
            return []
        actions = await self._consolidator.consolidate(records)
        for action in actions:
            if action.action_type == "deduplicate":
                secondary_ids = set(action.secondary_ids)
                self._memory_cache[user_id] = [
                    r for r in self._memory_cache.get(user_id, [])
                    if r.id not in secondary_ids
                ]
            elif action.action_type == "merge" and action.merged_content:
                primary = next(
                    (
                        r
                        for r in self._memory_cache.get(user_id, [])
                        if r.id == action.primary_id
                    ),
                    None,
                )
                if primary:
                    primary.content = action.merged_content
                    if action.new_importance:
                        primary.importance = min(100.0, action.new_importance)
            elif action.action_type == "strengthen":
                for r in self._memory_cache.get(user_id, []):
                    if r.id == action.primary_id and action.new_importance:
                        r.importance = min(100.0, action.new_importance)
            elif action.action_type == "archive":
                self._memory_cache[user_id] = [
                    r
                    for r in self._memory_cache.get(user_id, [])
                    if r.id != action.primary_id
                ]
        return actions

    # ----------------------------------------------------------
    # Forgetting
    # ----------------------------------------------------------

    async def forget_stale(self, user_id: str, max_age_days: float = 30.0) -> int:
        """Remove stale memories for a user."""
        import time

        now = time.time()
        records = self._memory_cache.get(user_id, [])
        before_count = len(records)
        self._memory_cache[user_id] = [
            r
            for r in records
            if (now - r.last_accessed) / 86400 < max_age_days
            or r.importance >= 40
            or r.access_count >= 2
        ]
        return before_count - len(self._memory_cache[user_id])

    # ----------------------------------------------------------
    # Search
    # ----------------------------------------------------------

    async def search(
        self,
        query: str,
        user_id: str,
        *,
        limit: int = 10,
    ) -> RetrievalResult:
        """Search memories for a user."""
        return await self.retrieve(query, user_id, limit=limit)

    # ----------------------------------------------------------
    # Serialization
    # ----------------------------------------------------------

    def to_dict(self, user_id: str) -> Dict[str, Any]:
        """Serialize memory state for a user."""
        records = self._memory_cache.get(user_id, [])
        return {
            "user_id": user_id,
            "memory_count": len(records),
            "memories": [
                {
                    "id": r.id,
                    "content": r.content,
                    "memory_type": r.memory_type.value,
                    "importance": r.importance,
                    "confidence": r.confidence,
                    "category": r.category,
                    "tags": r.tags,
                    "source": r.source.value,
                    "created_at": r.created_at,
                    "last_accessed": r.last_accessed,
                    "access_count": r.access_count,
                }
                for r in records
            ],
        }

    def from_dict(self, data: Dict[str, Any]) -> None:
        """Deserialize memory state."""
        user_id = data.get("user_id", "")
        memories_data = data.get("memories", [])
        records = []
        for mem_data in memories_data:
            from memory.interfaces import MemoryType, MemorySource, ExpiryPolicy
            records.append(
                MemoryRecord(
                    id=mem_data["id"],
                    user_id=user_id,
                    content=mem_data["content"],
                    memory_type=MemoryType(mem_data.get("memory_type", "long_term")),
                    importance=mem_data.get("importance", 50.0),
                    confidence=mem_data.get("confidence", 1.0),
                    category=mem_data.get("category", "general"),
                    tags=mem_data.get("tags", []),
                    source=MemorySource(mem_data.get("source", "user_message")),
                    expiry_policy=ExpiryPolicy.GRADUAL,
                    created_at=mem_data.get("created_at", 0.0),
                    last_accessed=mem_data.get("last_accessed", 0.0),
                    access_count=mem_data.get("access_count", 0),
                )
            )
        self._memory_cache[user_id] = records