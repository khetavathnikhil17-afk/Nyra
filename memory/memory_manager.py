"""
Memory Intelligence Layer — Memory Manager.

Central coordinator for all memory subsystems. Implements the
duck-typed interface the brain orchestrator expects (add/search/get_all/delete)
while routing through the intelligence layer for scoring, classification,
retrieval, consolidation, and forgetting.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from memory.consolidator import MemoryConsolidator
from memory.embedding import EmbeddingService
from memory.forgetting import MemoryForgetter
from memory.interfaces import (
    ExpiryPolicy,
    ForgettingDecision,
    MemoryRecord,
    MemorySource,
    MemoryType,
    PreferenceCategory,
    RelationshipState,
    RetrievalQuery,
    RetrievalResult,
    ScoringResult,
    UserPreferences,
)
from memory.memory_classifier import MemoryClassifier
from memory.preferences import PreferenceEngine
from memory.reranker import MemoryReranker
from memory.relationship import RelationshipEngine
from memory.retriever import HybridRetriever
from memory.scorer import MemoryScorer

logger = logging.getLogger("nyra.memory.manager")


class MemoryManager:
    """
    Central memory intelligence coordinator.

    Provides the interface the brain orchestrator expects:
        - add(content, user_id, **kwargs)
        - search(query, user_id, limit)
        - get_all(user_id)
        - delete(memory_id)

    Internally routes through the intelligence layer:
        1. Score importance
        2. Classify type
        3. Store in backend (Mem0)
        4. Retrieve with hybrid ranking
        5. Consolidate duplicates
        6. Forget low-value memories
        7. Track relationships
        8. Track preferences
    """

    def __init__(
        self,
        *,
        backend: Any = None,
        scorer: Optional[MemoryScorer] = None,
        classifier: Optional[MemoryClassifier] = None,
        retriever: Optional[HybridRetriever] = None,
        reranker: Optional[MemoryReranker] = None,
        embedding_service: Optional[EmbeddingService] = None,
        consolidator: Optional[MemoryConsolidator] = None,
        forgetter: Optional[MemoryForgetter] = None,
        relationship_engine: Optional[RelationshipEngine] = None,
        preference_engine: Optional[PreferenceEngine] = None,
    ) -> None:
        self._backend = backend
        self._scorer = scorer or MemoryScorer()
        self._classifier = classifier or MemoryClassifier()
        self._embedding_service = embedding_service or EmbeddingService()
        self._retriever = retriever or HybridRetriever(
            embedding_service=self._embedding_service,
        )
        self._reranker = reranker or MemoryReranker()
        self._consolidator = consolidator or MemoryConsolidator()
        self._forgetter = forgetter or MemoryForgetter()
        self._relationship_engine = relationship_engine or RelationshipEngine()
        self._preference_engine = preference_engine or PreferenceEngine()

        # In-memory caches (keyed by user_id)
        self._memory_cache: Dict[str, List[MemoryRecord]] = {}
        self._relationship_cache: Dict[str, RelationshipState] = {}
        self._preferences_cache: Dict[str, UserPreferences] = {}

        self._ready = False

    @property
    def is_ready(self) -> bool:
        return self._ready

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def initialize(self) -> None:
        """Initialize the memory manager and its subsystems."""
        # Refit the embedding service on existing memories
        await self._refit_embeddings()
        self._ready = True
        logger.info("MemoryManager initialized")

    async def shutdown(self) -> None:
        """Shut down the memory manager."""
        self._memory_cache.clear()
        self._relationship_cache.clear()
        self._preferences_cache.clear()
        self._ready = False
        logger.info("MemoryManager shut down")

    # ----------------------------------------------------------
    # Embedding management
    # ----------------------------------------------------------

    async def _refit_embeddings(self) -> None:
        """Refit the embedding service on all cached memories."""
        all_contents = []
        for memories in self._memory_cache.values():
            for mem in memories:
                all_contents.append(mem.content)

        if all_contents:
            self._embedding_service.fit(all_contents)
            # Re-embed all existing memories
            for memories in self._memory_cache.values():
                for mem in memories:
                    mem.embedding = self._embedding_service.embed(mem.content)
            logger.info(
                "Refit embeddings for %d memories", len(all_contents),
            )

    async def backfill_embeddings(self, user_id: Optional[str] = None) -> int:
        """
        Generate embeddings for memories that lack them.

        Args:
            user_id: If provided, only backfill for this user.
                     If None, backfill for all cached users.

        Returns:
            Number of memories backfilled.
        """
        count = 0
        target_users = (
            [user_id] if user_id else list(self._memory_cache.keys())
        )

        for uid in target_users:
            memories = self._memory_cache.get(uid, [])
            missing = [m for m in memories if m.embedding is None]
            if not missing:
                continue

            # Refit if we have new content
            contents = [m.content for m in missing]
            self._embedding_service.fit(contents)

            for mem in missing:
                mem.embedding = self._embedding_service.embed(mem.content)
                count += 1

        logger.info("Backfilled embeddings for %d memories", count)
        return count

    # ----------------------------------------------------------
    # Core interface (duck-typed for orchestrator compatibility)
    # ----------------------------------------------------------

    async def add(
        self,
        content: str,
        user_id: str,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Store a new memory with intelligence-layer processing.

        This is the primary write path. It:
        1. Scores importance
        2. Classifies type and metadata
        3. Creates a MemoryRecord
        4. Stores in the backend
        5. Updates relationship/preference caches
        """
        start = time.perf_counter()

        # Score importance
        context = kwargs.get("context", {})
        scoring = await self._scorer.score(content, context)

        # Classify type
        source = MemorySource(kwargs.get("source", "user_message"))
        memory_type, expiry, tags, category = await self._classifier.classify(
            content, scoring, source,
        )

        # Build the memory record
        record = MemoryRecord(
            content=content,
            memory_type=memory_type,
            importance=scoring.score,
            confidence=1.0,
            tags=tags,
            source=source,
            expiry_policy=expiry,
            user_id=user_id,
            category=category,
            metadata=kwargs.get("metadata", {}),
        )

        # Auto-generate embedding for the new memory
        record.embedding = self._embedding_service.embed(content)

        # Store in backend
        backend_result = None
        if self._backend is not None:
            try:
                if hasattr(self._backend, "add"):
                    backend_result = await self._backend.add(
                        content=content,
                        user_id=user_id,
                        importance=scoring.score,
                        metadata=record.to_dict(),
                    )
                    # Capture returned ID if available
                    if isinstance(backend_result, dict):
                        record.id = backend_result.get("id", record.id)
                elif hasattr(self._backend, "store"):
                    backend_result = await self._backend.store(
                        content=content,
                        user_id=user_id,
                        importance=scoring.score,
                    )
            except Exception as exc:
                logger.warning("Backend storage failed: %s", exc)

        # Cache locally
        if user_id not in self._memory_cache:
            self._memory_cache[user_id] = []
        self._memory_cache[user_id].append(record)

        # Update relationship
        await self._update_relationship(user_id, content, kwargs)

        # Update preferences
        await self._update_preferences(user_id, content)

        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(
            "Stored memory [%s] for %s (importance=%.1f, type=%s) in %.1fms",
            record.id, user_id, scoring.score, memory_type.value, elapsed,
        )

        return {
            "id": record.id,
            "importance": scoring.score,
            "memory_type": memory_type.value,
            "category": category,
            "tags": tags,
            "backend_result": backend_result,
        }

    async def search(
        self,
        query: str,
        user_id: str,
        limit: int = 10,
        **kwargs: Any,
    ) -> Any:
        """
        Search for relevant memories using hybrid retrieval.

        This is the primary read path for the brain pipeline.
        """
        retrieval_query = RetrievalQuery(
            query=query,
            user_id=user_id,
            max_results=limit,
            memory_types=kwargs.get("memory_types"),
            min_importance=kwargs.get("min_importance", 0.0),
            tags=kwargs.get("tags"),
            context_hint=kwargs.get("context_hint"),
        )

        # Get candidates from cache or backend
        candidates = await self._get_candidates(user_id)

        # Get relationship and preference state for relevance boosting
        relationship = self._relationship_cache.get(user_id)
        preferences = self._preferences_cache.get(user_id)

        # Hybrid retrieval
        result = await self._retriever.retrieve(
            retrieval_query, candidates, relationship, preferences,
        )

        # Rerank with cross-signal scoring
        reranked = await self._reranker.rerank(
            result.memories, retrieval_query, relationship, preferences,
        )

        # Mark accessed memories
        for mem in reranked:
            mem.access()

        # Return in the format the context engine expects
        return {
            "results": [
                {
                    "id": m.id,
                    "memory": m.content,
                    "content": m.content,
                    "score": m.retrieval_score,
                    "importance": m.importance,
                    "category": m.category,
                    "created_at": str(m.created_at),
                    "updated_at": str(m.updated_at),
                    "metadata": m.metadata,
                }
                for m in reranked
            ]
        }

    async def get_all(
        self,
        user_id: str,
        **kwargs: Any,
    ) -> Any:
        """Get all memories for a user."""
        candidates = await self._get_candidates(user_id)
        return {
            "results": [
                {
                    "id": m.id,
                    "memory": m.content,
                    "content": m.content,
                    "score": m.retrieval_score,
                    "importance": m.importance,
                    "category": m.category,
                    "created_at": str(m.created_at),
                    "updated_at": str(m.updated_at),
                }
                for m in candidates
            ]
        }

    async def delete(
        self,
        memory_id: str,
        **kwargs: Any,
    ) -> bool:
        """Delete a memory by ID."""
        # Remove from cache
        for user_id, memories in self._memory_cache.items():
            before = len(memories)
            self._memory_cache[user_id] = [
                m for m in memories if m.id != memory_id
            ]
            if len(self._memory_cache[user_id]) < before:
                logger.debug("Deleted memory %s from cache", memory_id)
                return True

        # Try backend
        if self._backend and hasattr(self._backend, "delete"):
            try:
                return await self._backend.delete(memory_id)
            except Exception as exc:
                logger.warning("Backend delete failed: %s", exc)

        return False

    # ----------------------------------------------------------
    # Intelligence operations
    # ----------------------------------------------------------

    async def consolidate(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Run consolidation on a user's memories.

        Returns a list of actions taken.
        """
        memories = await self._get_candidates(user_id)
        actions = await self._consolidator.consolidate(memories)

        results = []
        for action in actions:
            if action.action_type == "deduplicate":
                for secondary_id in action.secondary_ids:
                    await self.delete(secondary_id)
            elif action.action_type == "merge":
                # Update primary with merged content
                primary = next(
                    (m for m in memories if m.id == action.primary_id), None,
                )
                if primary and action.merged_content:
                    primary.content = action.merged_content
                    primary.updated_at = time.time()
                if action.new_importance:
                    primary.importance = action.new_importance
                for secondary_id in action.secondary_ids:
                    await self.delete(secondary_id)
            elif action.action_type == "strengthen":
                primary = next(
                    (m for m in memories if m.id == action.primary_id), None,
                )
                if primary and action.new_importance:
                    primary.importance = action.new_importance
            elif action.action_type == "archive":
                await self.delete(action.primary_id)

            results.append({
                "action": action.action_type,
                "primary_id": action.primary_id,
                "reasoning": action.reasoning,
            })

        return results

    async def forget(self, user_id: str, session_ended: bool = False) -> List[Dict[str, Any]]:
        """
        Run forgetting on a user's memories.

        Returns a list of forgotten memory IDs.
        """
        memories = await self._get_candidates(user_id)
        decisions = await self._forgetter.evaluate(memories, session_ended)

        forgotten = []
        for decision in decisions:
            await self.delete(decision.memory_id)
            forgotten.append({
                "memory_id": decision.memory_id,
                "reason": decision.reason,
                "category": decision.category,
            })

        return forgotten

    def get_relationship(self, user_id: str) -> RelationshipState:
        """Get the relationship state for a user."""
        if user_id not in self._relationship_cache:
            self._relationship_cache[user_id] = RelationshipState(user_id=user_id)
        return self._relationship_cache[user_id]

    def get_preferences(self, user_id: str) -> UserPreferences:
        """Get the preferences for a user."""
        if user_id not in self._preferences_cache:
            self._preferences_cache[user_id] = UserPreferences(user_id=user_id)
        return self._preferences_cache[user_id]

    # ----------------------------------------------------------
    # Internal helpers
    # ----------------------------------------------------------

    async def _get_candidates(self, user_id: str) -> List[MemoryRecord]:
        """Get candidate memories from cache or backend."""
        # Check cache first
        if user_id in self._memory_cache and self._memory_cache[user_id]:
            return self._memory_cache[user_id]

        # Fall back to backend
        if self._backend is not None:
            try:
                raw = None
                if hasattr(self._backend, "get_all"):
                    raw = await self._backend.get_all(user_id=user_id)
                elif hasattr(self._backend, "search"):
                    raw = await self._backend.search(
                        query="", user_id=user_id, limit=100,
                    )

                if raw:
                    items = (
                        raw if isinstance(raw, list)
                        else raw.get("results", []) if isinstance(raw, dict)
                        else []
                    )
                    memories = []
                    for item in items:
                        if isinstance(item, dict):
                            mem = MemoryRecord(
                                id=item.get("id", ""),
                                content=item.get("memory", item.get("content", "")),
                                importance=float(item.get("importance", item.get("score", 0.5))) * 100,
                                user_id=user_id,
                                category=item.get("category", "general"),
                                created_at=float(item.get("created_at", time.time())),
                                updated_at=float(item.get("updated_at", time.time())),
                                metadata=item.get("metadata", {}),
                            )
                            # Auto-generate embedding for backend-sourced memories
                            mem.embedding = self._embedding_service.embed(
                                mem.content,
                            )
                            memories.append(mem)
                    self._memory_cache[user_id] = memories
                    return memories
            except Exception as exc:
                logger.warning("Backend retrieval failed: %s", exc)

        return []

    async def _update_relationship(
        self,
        user_id: str,
        content: str,
        kwargs: Dict[str, Any],
    ) -> None:
        """Update relationship state from a conversation exchange."""
        state = self.get_relationship(user_id)
        await self._relationship_engine.analyze_exchange(
            state=state,
            user_message=content,
            response_text=kwargs.get("response", ""),
            sentiment=kwargs.get("sentiment", "neutral"),
            emotional_intensity=kwargs.get("emotional_intensity", 0.0),
        )

    async def _update_preferences(
        self,
        user_id: str,
        content: str,
    ) -> None:
        """Update preferences from a conversation exchange."""
        prefs = self.get_preferences(user_id)
        await self._preference_engine.extract_preferences(
            content, prefs, user_id,
        )
