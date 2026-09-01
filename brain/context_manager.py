"""
Brain Module — Context Manager.

Token-aware context window management with prioritization and
compression. Handles fitting conversation history, memories, and
tool outputs within model token limits.

Features:
- Token-aware context windows
- Priority-based message selection
- Conversation compression
- Dynamic budget allocation
- Multi-tier context (recent full, older compressed, summary)
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from brain.interfaces import ConversationTurn, MemoryItem
from brain.summarizer import RollingSummary, SegmentSummary
from brain.token_counter import BudgetAllocation, BudgetManager, TokenCounter

logger = logging.getLogger("nyra.brain.context_manager")


# ============================================================
# Data structures
# ============================================================


@dataclass
class ContextWindow:
    """Assembled token-aware context window."""
    # Full recent turns (most recent, fit budget)
    recent_turns: List[ConversationTurn]
    # Compressed older turns (key info extracted)
    compressed_turns: List[ConversationTurn]
    # Summary of older conversation
    conversation_summary: Optional[RollingSummary]
    # Selected memories (within budget)
    memories: List[MemoryItem]
    # Tool outputs (within budget)
    tool_outputs: Dict[str, Any]
    # Token counts
    recent_tokens: int
    compressed_tokens: int
    summary_tokens: int
    memory_tokens: int
    tool_tokens: int
    total_tokens: int
    # Budget
    budget: BudgetAllocation
    # Metrics
    turns_dropped: int
    turns_compressed: int
    compression_ratio: float

    @property
    def fits_in_budget(self) -> bool:
        return self.total_tokens <= self.budget.conversation + self.budget.memories + self.budget.tool_outputs


@dataclass
class CompressionResult:
    """Result of compressing a set of turns."""
    compressed_turns: List[ConversationTurn]
    facts_extracted: List[str]
    tokens_saved: int
    original_tokens: int
    compressed_tokens: int

    @property
    def compression_ratio(self) -> float:
        if self.original_tokens == 0:
            return 1.0
        return self.compressed_tokens / self.original_tokens


# ============================================================
# Context Manager
# ============================================================


class ContextManager:
    """
    Token-aware context window manager.

    Manages the allocation of tokens across conversation history,
    memories, and tool outputs. Supports:
    - Recent turns (full text)
    - Compressed older turns (key facts only)
    - Rolling summaries for very old turns
    """

    # Priority weights for message selection
    DEFAULT_PRIORITY_WEIGHTS = {
        "recency": 0.4,      # More recent = higher priority
        "relevance": 0.3,    # Topic relevance to current message
        "emotional": 0.2,    # Emotional content
        "informational": 0.1,  # Fact density
    }

    # Compression thresholds
    COMPRESS_AFTER_TURNS: int = 30
    SUMMARIZE_AFTER_TURNS: int = 60

    def __init__(
        self,
        budget_manager: Optional[BudgetManager] = None,
        priority_weights: Optional[Dict[str, float]] = None,
    ) -> None:
        self._budget_manager = budget_manager or BudgetManager()
        self._counter = self._budget_manager.counter
        self._weights = priority_weights or self.DEFAULT_PRIORITY_WEIGHTS.copy()

    @property
    def budget_manager(self) -> BudgetManager:
        return self._budget_manager

    async def build_context_window(
        self,
        conversation_history: List[ConversationTurn],
        memories: List[MemoryItem],
        tool_outputs: Dict[str, Any],
        current_message: str,
        rolling_summary: Optional[RollingSummary] = None,
        system_prompt_tokens: int = 0,
        response_tokens: int = 0,
    ) -> ContextWindow:
        """
        Build a token-aware context window.

        Allocates tokens across components and selects the most
        relevant content within budget.
        """
        # Compute budget allocation
        budget = self._budget_manager.allocate(system_prompt_tokens, response_tokens)

        # Process conversation history
        recent_turns, compressed_turns, summary, tokens_used, dropped, compressed = (
            await self._process_conversation(
                conversation_history, budget.conversation, current_message, rolling_summary,
            )
        )

        # Select memories within budget
        selected_memories, memory_tokens = self._select_memories(
            memories, budget.memories, current_message,
        )

        # Trim tool outputs
        trimmed_tools, tool_tokens = self._trim_tool_outputs(
            tool_outputs, budget.tool_outputs,
        )

        # Compute totals
        recent_tokens = self._counter.count_conversation_turns(recent_turns)
        compressed_tokens = self._counter.count_conversation_turns(compressed_turns)
        summary_tokens = summary.total_tokens if summary else 0
        total_tokens = recent_tokens + compressed_tokens + summary_tokens + memory_tokens + tool_tokens

        # Compression ratio
        original_tokens = self._counter.count_conversation_turns(conversation_history)
        compression_ratio = total_tokens / original_tokens if original_tokens > 0 else 1.0

        return ContextWindow(
            recent_turns=recent_turns,
            compressed_turns=compressed_turns,
            conversation_summary=summary,
            memories=selected_memories,
            tool_outputs=trimmed_tools,
            recent_tokens=recent_tokens,
            compressed_tokens=compressed_tokens,
            summary_tokens=summary_tokens,
            memory_tokens=memory_tokens,
            tool_tokens=tool_tokens,
            total_tokens=total_tokens,
            budget=budget,
            turns_dropped=dropped,
            turns_compressed=compressed,
            compression_ratio=compression_ratio,
        )

    # ----------------------------------------------------------
    # Conversation processing
    # ----------------------------------------------------------

    async def _process_conversation(
        self,
        history: List[ConversationTurn],
        token_budget: int,
        current_message: str,
        rolling_summary: Optional[RollingSummary],
    ) -> Tuple[
        List[ConversationTurn],
        List[ConversationTurn],
        Optional[RollingSummary],
        int,
        int,
        int,
    ]:
        """
        Process conversation history into recent + compressed + summary.

        Returns:
            (recent_turns, compressed_turns, summary, tokens_used, dropped, compressed)
        """
        if not history:
            return [], [], rolling_summary, 0, 0, 0

        total_turns = len(history)

        # Tier 1: Most recent turns (full text)
        # Keep turns that fit in budget
        recent_count = 0
        recent_tokens = 0
        for i in range(total_turns - 1, -1, -1):
            turn = history[i]
            turn_tokens = self._counter.count_conversation_turns([turn])
            if recent_tokens + turn_tokens > token_budget * 0.7:
                break
            recent_tokens += turn_tokens
            recent_count += 1

        recent_turns = history[-recent_count:] if recent_count > 0 else []
        remaining = history[:-recent_count] if recent_count < total_turns else []

        # Tier 2: Older turns (compress to key facts)
        compressed_turns = []
        compressed_tokens = 0
        dropped = 0

        if remaining:
            # Check if we need to summarize
            if len(remaining) > self.SUMMARIZE_AFTER_TURNS:
                # Split: some compressed, rest summarized
                split_point = len(remaining) - self.COMPRESS_AFTER_TURNS
                to_compress = remaining[:split_point]
                to_summarize = remaining[split_point:]

                # Compress older turns
                compression = await self._compress_turns(to_compress, current_message)
                compressed_turns = compression.compressed_turns
                compressed_tokens = compression.compressed_tokens
                dropped = len(to_compress) - len(compressed_turns)

                # Summarize the middle section
                from brain.summarizer import ConversationSummarizer
                summarizer = ConversationSummarizer()
                segment = await summarizer.summarize_segment(
                    to_summarize, segment_id=0, start_turn=len(to_compress),
                )
                rolling_summary = await summarizer.update_rolling_summary(
                    rolling_summary, segment,
                )
            else:
                # Just compress
                compression = await self._compress_turns(remaining, current_message)
                compressed_turns = compression.compressed_turns
                compressed_tokens = compression.compressed_tokens
                dropped = len(remaining) - len(compressed_turns)

        tokens_used = recent_tokens + compressed_tokens
        return recent_turns, compressed_turns, rolling_summary, tokens_used, dropped, len(compressed_turns)

    # ----------------------------------------------------------
    # Turn compression
    # ----------------------------------------------------------

    async def _compress_turns(
        self,
        turns: List[ConversationTurn],
        current_message: str,
    ) -> CompressionResult:
        """
        Compress turns by extracting key facts and emotional content.

        Replaces long messages with compact summaries while
        preserving important information.
        """
        if not turns:
            return CompressionResult(
                compressed_turns=[],
                facts_extracted=[],
                tokens_saved=0,
                original_tokens=0,
                compressed_tokens=0,
            )

        original_tokens = self._counter.count_conversation_turns(turns)
        compressed = []
        facts = []

        for turn in turns:
            content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
            if not content and isinstance(turn, dict):
                content = turn.get("content", "")

            if not content:
                continue

            # Extract key info
            role = getattr(turn, "role", "unknown") if hasattr(turn, "role") else "unknown"
            if isinstance(turn, dict):
                role = turn.get("role", "unknown")

            # Compress: keep role + truncated content with facts
            compressed_content = self._compress_message(content, current_message)
            if compressed_content:
                compressed_turn = ConversationTurn(
                    role=role,
                    content=compressed_content,
                    timestamp=getattr(turn, "timestamp", "") if hasattr(turn, "timestamp") else "",
                )
                compressed.append(compressed_turn)

                # Extract facts
                if any(kw in content.lower() for kw in [
                    "my name", "i am", "i work", "i live", "i have",
                    "my favorite", "remember", "important",
                ]):
                    facts.append(content[:100])

        compressed_tokens = self._counter.count_conversation_turns(compressed)

        return CompressionResult(
            compressed_turns=compressed,
            facts_extracted=facts,
            tokens_saved=original_tokens - compressed_tokens,
            original_tokens=original_tokens,
            compressed_tokens=compressed_tokens,
        )

    def _compress_message(self, content: str, current_message: str) -> str:
        """Compress a single message to key information."""
        if len(content) < 50:
            return content

        # Keep first sentence (often the key point)
        sentences = content.split(".")
        first_sentence = sentences[0].strip() if sentences else content[:100]

        # Add emotional content if present
        emotional_words = [
            "love", "hate", "happy", "sad", "angry", "excited",
            "miss", "feel", "feeling", "emotion",
        ]
        has_emotion = any(w in content.lower() for w in emotional_words)
        emotion_note = " [emotional]" if has_emotion else ""

        return f"{first_sentence}{emotion_note}"

    # ----------------------------------------------------------
    # Memory selection
    # ----------------------------------------------------------

    def _select_memories(
        self,
        memories: List[MemoryItem],
        token_budget: int,
        current_message: str,
    ) -> Tuple[List[MemoryItem], int]:
        """Select most relevant memories within token budget."""
        if not memories:
            return [], 0

        # Score memories by relevance to current message
        scored = []
        msg_words = set(current_message.lower().split())

        for mem in memories:
            score = 0.0
            mem_words = set(mem.content.lower().split())

            # Word overlap
            overlap = msg_words & mem_words
            if msg_words:
                score += len(overlap) / len(msg_words) * 0.5

            # Importance
            score += mem.importance * 0.3

            # Recency (if available)
            if mem.created_at:
                try:
                    created = float(mem.created_at)
                    age_hours = (time.time() - created) / 3600
                    recency = max(0, 1.0 - age_hours / 168)  # Decay over 1 week
                    score += recency * 0.2
                except (ValueError, TypeError):
                    pass

            scored.append((score, mem))

        # Sort by score
        scored.sort(key=lambda x: -x[0])

        # Select within budget
        selected = []
        tokens_used = 0
        for score, mem in scored:
            mem_tokens = self._counter.count_tokens(mem.content) + 10  # overhead
            if tokens_used + mem_tokens > token_budget:
                break
            selected.append(mem)
            tokens_used += mem_tokens

        return selected, tokens_used

    # ----------------------------------------------------------
    # Tool output trimming
    # ----------------------------------------------------------

    def _trim_tool_outputs(
        self,
        outputs: Dict[str, Any],
        token_budget: int,
    ) -> Tuple[Dict[str, Any], int]:
        """Trim tool outputs to fit token budget."""
        if not outputs:
            return {}, 0

        trimmed = {}
        tokens_used = 0

        # Keep most recent outputs
        items = list(outputs.items())
        for key, value in items[-5:]:  # Max 5 outputs
            value_str = str(value)
            value_tokens = self._counter.count_tokens(value_str)
            if tokens_used + value_tokens > token_budget:
                # Truncate value
                max_chars = int((token_budget - tokens_used) * 4)
                if max_chars > 0:
                    trimmed[key] = value_str[:max_chars] + "..."
                break
            trimmed[key] = value
            tokens_used += value_tokens

        return trimmed, tokens_used

    # ----------------------------------------------------------
    # Compression metrics
    # ----------------------------------------------------------

    def compute_compression_metrics(
        self,
        original_turns: List[ConversationTurn],
        window: ContextWindow,
    ) -> Dict[str, Any]:
        """Compute compression and efficiency metrics."""
        original_tokens = self._counter.count_conversation_turns(original_turns)

        return {
            "original_turns": len(original_turns),
            "recent_turns": len(window.recent_turns),
            "compressed_turns": len(window.compressed_turns),
            "turns_dropped": window.turns_dropped,
            "original_tokens": original_tokens,
            "final_tokens": window.total_tokens,
            "compression_ratio": window.compression_ratio,
            "token_savings": original_tokens - window.total_tokens,
            "budget_utilization": (
                window.total_tokens / window.budget.available_for_content
                if window.budget.available_for_content > 0
                else 0.0
            ),
        }
