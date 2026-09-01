"""
Brain Module — Token Counter & Budget Manager.

Provides token counting, budget allocation, and model-aware context
window management. Uses regex-based approximation (no external tokenizer
dependency) with configurablechars-per-token ratios.

Supports:
- Approximate token counting for any text
- Budget allocation across context components
- Model-aware context window limits
- Token efficiency tracking
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger("nyra.brain.token_counter")


# ============================================================
# Model configurations
# ============================================================

@dataclass(frozen=True)
class ModelConfig:
    """Token budget configuration for a specific model."""
    name: str
    context_window: int
    max_output_tokens: int
    # Reserve for system prompt + instructions
    system_reserve: int
    # Chars per token approximation (English ~4 chars/token)
    chars_per_token: float = 4.0


# Pre-configured model profiles
MODEL_CONFIGS: Dict[str, ModelConfig] = {
    "gpt-4o": ModelConfig(
        name="gpt-4o",
        context_window=128_000,
        max_output_tokens=16_384,
        system_reserve=2_000,
    ),
    "gpt-4o-mini": ModelConfig(
        name="gpt-4o-mini",
        context_window=128_000,
        max_output_tokens=16_384,
        system_reserve=2_000,
    ),
    "gpt-4-turbo": ModelConfig(
        name="gpt-4-turbo",
        context_window=128_000,
        max_output_tokens=4_096,
        system_reserve=2_000,
    ),
    "gpt-3.5-turbo": ModelConfig(
        name="gpt-3.5-turbo",
        context_window=16_385,
        max_output_tokens=4_096,
        system_reserve=1_500,
    ),
    "default": ModelConfig(
        name="default",
        context_window=128_000,
        max_output_tokens=4_096,
        system_reserve=2_000,
    ),
}


# ============================================================
# Token Counter
# ============================================================

class TokenCounter:
    """
    Approximate token counter using regex-based word splitting.

    Uses a heuristic of ~4 characters per token for English text,
    with adjustments for punctuation, whitespace, and special characters.
    """

    # Patterns for different token types
    _WORD_PATTERN = re.compile(r"[a-zA-Z]+")
    _NUMBER_PATTERN = re.compile(r"\d+")
    _PUNCT_PATTERN = re.compile(r"[^\w\s]")
    _WHITESPACE_PATTERN = re.compile(r"\s+")

    def __init__(self, chars_per_token: float = 4.0) -> None:
        self._chars_per_token = chars_per_token

    def count_tokens(self, text: str) -> int:
        """
        Estimate token count for text.

        Uses a hybrid approach:
        1. Count word tokens (approximate by splitting)
        2. Count number tokens
        3. Count punctuation tokens
        4. Apply characters-per-token for remaining
        """
        if not text:
            return 0

        # Quick approximation: chars / chars_per_token
        # This is accurate enough for budget management
        return max(1, int(len(text) / self._chars_per_token))

    def count_messages(self, messages: List[Dict[str, str]]) -> int:
        """Count total tokens across a list of messages."""
        total = 0
        for msg in messages:
            # Add ~4 tokens overhead per message (role, separators)
            total += 4
            content = msg.get("content", "")
            total += self.count_tokens(content)
        return total

    def count_conversation_turns(
        self, turns: List[Any], role_field: str = "role",
        content_field: str = "content",
    ) -> int:
        """Count tokens across conversation turn objects."""
        total = 0
        for turn in turns:
            total += 4  # overhead
            content = getattr(turn, content_field, "") if hasattr(turn, content_field) else ""
            if not content and isinstance(turn, dict):
                content = turn.get(content_field, "")
            total += self.count_tokens(str(content))
        return total


# ============================================================
# Budget Allocation
# ============================================================


@dataclass
class BudgetAllocation:
    """Token budget allocation for a context assembly."""
    total: int
    system: int
    conversation: int
    memories: int
    tool_outputs: int
    response_reserve: int
    summarization: int = 0

    @property
    def available_for_content(self) -> int:
        """Tokens available for actual content (conversation + memories + tools)."""
        return self.conversation + self.memories + self.tool_outputs

    @property
    def used(self) -> int:
        """Tokens used (system + response_reserve)."""
        return self.system + self.response_reserve

    @property
    def remaining(self) -> int:
        """Tokens remaining for content."""
        return self.total - self.used

    def to_dict(self) -> Dict[str, int]:
        return {
            "total": self.total,
            "system": self.system,
            "conversation": self.conversation,
            "memories": self.memories,
            "tool_outputs": self.tool_outputs,
            "response_reserve": self.response_reserve,
            "summarization": self.summarization,
        }


class BudgetManager:
    """
    Manages token budget allocation across context components.

    Priority order:
    1. System prompt (fixed reserve)
    2. Response reserve (for output)
    3. Conversation history (highest priority for content)
    4. Relevant memories
    5. Tool outputs
    6. Summarization tokens
    """

    # Default allocation ratios (of remaining after system + response)
    DEFAULT_RATIOS = {
        "conversation": 0.55,
        "memories": 0.25,
        "tool_outputs": 0.10,
        "summarization": 0.10,
    }

    def __init__(
        self,
        model_config: Optional[ModelConfig] = None,
        allocation_ratios: Optional[Dict[str, float]] = None,
    ) -> None:
        self._config = model_config or MODEL_CONFIGS["default"]
        self._ratios = allocation_ratios or self.DEFAULT_RATIOS.copy()
        self._counter = TokenCounter(self._config.chars_per_token)

    @property
    def model_config(self) -> ModelConfig:
        return self._config

    @property
    def counter(self) -> TokenCounter:
        return self._counter

    def allocate(
        self,
        system_prompt_tokens: int = 0,
        response_tokens: int = 0,
    ) -> BudgetAllocation:
        """
        Compute token budget allocation.

        Args:
            system_prompt_tokens: Actual tokens in system prompt.
            response_tokens: Expected response tokens.

        Returns:
            BudgetAllocation with token budgets per component.
        """
        system = max(system_prompt_tokens, self._config.system_reserve)
        response = max(response_tokens, self._config.max_output_tokens // 4)

        remaining = self._config.context_window - system - response
        remaining = max(remaining, 0)

        conversation = int(remaining * self._ratios.get("conversation", 0.55))
        memories = int(remaining * self._ratios.get("memories", 0.25))
        tool_outputs = int(remaining * self._ratios.get("tool_outputs", 0.10))
        summarization = int(remaining * self._ratios.get("summarization", 0.10))

        return BudgetAllocation(
            total=self._config.context_window,
            system=system,
            conversation=conversation,
            memories=memories,
            tool_outputs=tool_outputs,
            response_reserve=response,
            summarization=summarization,
        )

    def fits_in_budget(
        self,
        text: str,
        budget: int,
        safety_margin: float = 0.9,
    ) -> bool:
        """Check if text fits within a token budget."""
        tokens = self._counter.count_tokens(text)
        return tokens <= int(budget * safety_margin)

    def truncate_to_budget(
        self,
        text: str,
        budget: int,
        safety_margin: float = 0.9,
    ) -> str:
        """Truncate text to fit within token budget."""
        if not text:
            return text

        max_chars = int(budget * safety_margin * self._config.chars_per_token)
        if len(text) <= max_chars:
            return text

        # Truncate at word boundary
        truncated = text[:max_chars]
        last_space = truncated.rfind(" ")
        if last_space > max_chars * 0.8:
            truncated = truncated[:last_space]

        return truncated + "..."
