"""
Context Engine — Assembles all available context for response generation.

Merges conversation history, memories, user profile, emotional state,
and tool outputs into a single Context object.

Upgraded with:
- Token-aware context windows
- Automatic summarization for long conversations
- Rolling summaries
- Conversation compression
- Context prioritization
- Memory injection
- Emotion/personality/relationship carryover
- Support for conversations exceeding 1000 turns
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from brain.carryover import CarryoverManager, CarryoverState
from brain.context_manager import ContextManager, ContextWindow
from brain.exceptions import ContextBuildError
from brain.interfaces import (
    Context,
    ConversationTurn,
    EmotionalState,
    EmotionEngineProtocol,
    InputAnalysis,
    LongConversationMetrics,
    MemoryItem,
    MemoryStoreProtocol,
    UserProfile,
    UserStoreProtocol,
)
from brain.long_conversation import LongConversationHandler
from brain.summarizer import RollingSummary
from brain.token_counter import BudgetManager, ModelConfig, TokenCounter

logger = logging.getLogger("nyra.brain.context_engine")


class ContextEngine:
    """
    Builds a unified Context from all available data sources.

    Upgraded features:
    - Token-aware context windows with budget management
    - Automatic conversation compression and summarization
    - Rolling summaries for long conversations
    - Emotion/personality/relationship carryover
    - Support for 1000+ turn conversations
    """

    MAX_MEMORIES: int = 20
    MAX_TOOL_OUTPUTS: int = 5

    # Threshold for activating long conversation handling
    LONG_CONVERSATION_THRESHOLD: int = 50

    def __init__(
        self,
        *,
        memory_store: Optional[MemoryStoreProtocol] = None,
        emotion_engine: Optional[EmotionEngineProtocol] = None,
        user_store: Optional[UserStoreProtocol] = None,
        model_config: Optional[ModelConfig] = None,
    ) -> None:
        self._memory_store = memory_store
        self._emotion_engine = emotion_engine
        self._user_store = user_store

        # Initialize subsystems
        self._budget_manager = BudgetManager(model_config)
        self._context_manager = ContextManager(self._budget_manager)
        self._long_conversation = LongConversationHandler(
            budget_manager=self._budget_manager,
        )
        self._carryover_manager = CarryoverManager()
        self._token_counter = self._budget_manager.counter

        # Rolling summaries per user
        self._rolling_summaries: Dict[str, RollingSummary] = {}

    @property
    def long_conversation_handler(self) -> LongConversationHandler:
        return self._long_conversation

    @property
    def carryover_manager(self) -> CarryoverManager:
        return self._carryover_manager

    @property
    def token_counter(self) -> TokenCounter:
        return self._token_counter

    async def build_context(
        self,
        user_message: str,
        user_id: str,
        conversation_history: List[ConversationTurn],
        input_analysis: Optional[InputAnalysis] = None,
        tool_outputs: Optional[Dict[str, Any]] = None,
        system_prompt_tokens: int = 0,
        response_tokens: int = 0,
    ) -> Context:
        """
        Assemble a complete Context from all available sources.

        Uses token-aware context windows and handles long conversations
        through summarization and compression.
        """
        start = time.perf_counter()

        try:
            # Parallelize independent async calls
            memories, emotional_state, user_profile = await asyncio.gather(
                self._retrieve_memories(user_message, user_id),
                self._get_emotional_state(user_id),
                self._get_user_profile(user_id),
            )

            # Apply carryover state if available
            emotional_state, user_profile = await self._apply_carryover(
                user_id, emotional_state, user_profile,
            )

            # Build token-aware context window
            context_window = await self._context_manager.build_context_window(
                conversation_history=conversation_history,
                memories=memories,
                tool_outputs=tool_outputs or {},
                current_message=user_message,
                rolling_summary=self._rolling_summaries.get(user_id),
                system_prompt_tokens=system_prompt_tokens,
                response_tokens=response_tokens,
            )

            # Build trimmed history for Context
            trimmed_history = context_window.recent_turns + context_window.compressed_turns

            # Build a minimal input_analysis if not provided
            if input_analysis is None:
                from brain.input_analyzer import InputAnalyzer
                analyzer = InputAnalyzer()
                input_analysis = await analyzer.analyze(user_message, user_id)

            # Build tool outputs (trimmed)
            trimmed_tools = context_window.tool_outputs

            elapsed = (time.perf_counter() - start) * 1000

            # Log metrics
            metrics = self._context_manager.compute_compression_metrics(
                conversation_history, context_window,
            )
            logger.debug(
                "Context built in %.1fms | turns: %d->%d | tokens: %d->%d | compression: %.2f",
                elapsed,
                metrics["original_turns"],
                metrics["recent_turns"] + metrics["compressed_turns"],
                metrics["original_tokens"],
                metrics["final_tokens"],
                metrics["compression_ratio"],
            )

            return Context(
                user_message=user_message,
                user_id=user_id,
                conversation_history=trimmed_history,
                memories=context_window.memories,
                user_profile=user_profile,
                emotional_state=emotional_state,
                tool_outputs=trimmed_tools,
                input_analysis=input_analysis,
            )
        except ContextBuildError:
            raise
        except Exception as exc:
            raise ContextBuildError(
                message=f"Context assembly failed: {exc}",
                module="context_engine",
                cause=exc,
            ) from exc

    async def process_long_conversation_turn(
        self,
        user_id: str,
        turn: ConversationTurn,
        emotional_state: Optional[EmotionalState] = None,
        user_profile: Optional[UserProfile] = None,
    ) -> Optional[str]:
        """
        Process a turn for long conversation handling.

        Returns a context string if a segment boundary was crossed.
        """
        return await self._long_conversation.process_turn(
            user_id, turn, emotional_state, user_profile,
        )

    async def get_long_conversation_context(
        self, user_id: str, token_budget: int = 2000,
    ) -> str:
        """Get context string for long conversation."""
        return await self._long_conversation.get_context_string(
            user_id, token_budget,
        )

    async def get_carryover_state(
        self, user_id: str,
    ) -> Optional[CarryoverState]:
        """Get carryover state for a user."""
        return self._carryover_manager.get_state(user_id)

    # ----------------------------------------------------------
    # Memory retrieval
    # ----------------------------------------------------------

    async def _retrieve_memories(self, query: str, user_id: str) -> List[MemoryItem]:
        """Retrieve relevant memories from the memory store."""
        if self._memory_store is None:
            return []

        try:
            if hasattr(self._memory_store, "search"):
                raw = await self._memory_store.search(query=query, user_id=user_id, limit=self.MAX_MEMORIES)
            elif hasattr(self._memory_store, "get_all"):
                raw = await self._memory_store.get_all(user_id=user_id)
            else:
                return []

            memories: List[MemoryItem] = []
            items = raw if isinstance(raw, list) else raw.get("results", []) if isinstance(raw, dict) else []

            for item in items[: self.MAX_MEMORIES]:
                if isinstance(item, dict):
                    memories.append(
                        MemoryItem(
                            id=item.get("id", ""),
                            content=item.get("memory", item.get("content", "")),
                            category=item.get("category", "general"),
                            importance=float(item.get("importance", item.get("score", 0.5))),
                            created_at=item.get("updated_at", item.get("created_at", "")),
                            metadata=item.get("metadata", {}),
                        )
                    )
            return memories
        except Exception as exc:
            logger.warning("Memory retrieval failed (non-fatal): %s", exc)
            return []

    # ----------------------------------------------------------
    # Emotional state
    # ----------------------------------------------------------

    async def _get_emotional_state(self, user_id: str) -> EmotionalState:
        """Get current emotional state from the emotion engine."""
        if self._emotion_engine is None:
            return EmotionalState()

        try:
            if hasattr(self._emotion_engine, "get_state"):
                state = await self._emotion_engine.get_state(user_id)
                if isinstance(state, EmotionalState):
                    return state
                if isinstance(state, dict):
                    return EmotionalState(**{k: v for k, v in state.items() if k in EmotionalState.__dataclass_fields__})
        except Exception as exc:
            logger.warning("Emotion state retrieval failed (non-fatal): %s", exc)

        return EmotionalState()

    # ----------------------------------------------------------
    # User profile
    # ----------------------------------------------------------

    async def _get_user_profile(self, user_id: str) -> UserProfile:
        """Get user profile from the user store."""
        if self._user_store is None:
            return UserProfile(user_id=user_id)

        try:
            if hasattr(self._user_store, "get_profile"):
                profile = await self._user_store.get_profile(user_id)
                if isinstance(profile, UserProfile):
                    return profile
                if isinstance(profile, dict):
                    return UserProfile(**{k: v for k, v in profile.items() if k in UserProfile.__dataclass_fields__})
        except Exception as exc:
            logger.warning("User profile retrieval failed (non-fatal): %s", exc)

        return UserProfile(user_id=user_id)

    # ----------------------------------------------------------
    # Carryover
    # ----------------------------------------------------------

    async def _apply_carryover(
        self,
        user_id: str,
        emotional_state: EmotionalState,
        user_profile: UserProfile,
    ) -> tuple[EmotionalState, UserProfile]:
        """Apply carryover state to current context."""
        return await self._carryover_manager.apply_to_context(
            user_id, emotional_state, user_profile,
        )

    async def _extract_carryover(
        self,
        user_id: str,
        emotional_state: EmotionalState,
        user_profile: UserProfile,
        conversation_history: List[ConversationTurn],
        personality_guidance: Optional[Dict[str, Any]] = None,
    ) -> CarryoverState:
        """Extract carryover state from current context."""
        return await self._carryover_manager.extract_from_context(
            user_id,
            emotional_state=emotional_state,
            user_profile=user_profile,
            conversation_history=conversation_history,
            personality_guidance=personality_guidance,
        )

    # ----------------------------------------------------------
    # Token counting
    # ----------------------------------------------------------

    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return self._token_counter.count_tokens(text)

    def count_conversation_tokens(
        self, turns: List[ConversationTurn],
    ) -> int:
        """Count total tokens in conversation turns."""
        return self._token_counter.count_conversation_turns(turns)

    def get_budget_allocation(
        self,
        system_prompt_tokens: int = 0,
        response_tokens: int = 0,
    ) -> Dict[str, int]:
        """Get token budget allocation."""
        budget = self._budget_manager.allocate(system_prompt_tokens, response_tokens)
        return budget.to_dict()
