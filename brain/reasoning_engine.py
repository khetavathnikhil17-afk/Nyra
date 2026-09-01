"""
Reasoning Engine — Chooses strategy, assesses confidence, and decides
what external resources (memory, search, tools) are needed.

Pure rule-based — no LLM calls. Latency target: < 30ms.
"""

from __future__ import annotations

import logging
import time
from typing import List

from brain.exceptions import ReasoningError
from brain.interfaces import (
    Context,
    Intent,
    ReasoningOutput,
    ReasoningStrategy,
    Sentiment,
)

logger = logging.getLogger("nyra.brain.reasoning_engine")


class ReasoningEngine:
    """Determines the best reasoning strategy for a given context."""

    async def reason(self, context: Context) -> ReasoningOutput:
        """Analyze context and produce a reasoning plan."""
        start = time.perf_counter()

        try:
            analysis = context.input_analysis
            strategy = self._select_strategy(context)
            confidence = self._assess_confidence(context, strategy)
            needs_memory = self._needs_memory(context, strategy)
            needs_search = self._needs_search(context, strategy)
            needs_tools = self._needs_tools(context, strategy)
            tool_names = self._identify_tools(context)
            chain = self._build_reasoning_chain(context, strategy)

            elapsed = (time.perf_counter() - start) * 1000

            return ReasoningOutput(
                strategy=strategy,
                confidence=confidence,
                needs_memory=needs_memory,
                needs_search=needs_search,
                needs_tools=needs_tools,
                tool_names=tool_names,
                reasoning_chain=chain,
                reasoning_latency_ms=elapsed,
            )
        except ReasoningError:
            raise
        except Exception as exc:
            raise ReasoningError(
                message=f"Reasoning failed: {exc}",
                module="reasoning_engine",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # Strategy selection
    # ----------------------------------------------------------

    def _select_strategy(self, context: Context) -> ReasoningStrategy:
        analysis = context.input_analysis
        emotional = context.emotional_state

        # Emotional support takes priority when sentiment is negative
        if analysis.sentiment in (Sentiment.VERY_NEGATIVE, Sentiment.NEGATIVE):
            if analysis.intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
                return ReasoningStrategy.EMOTIONAL_SUPPORT

        # Flirt / playful
        if analysis.intent == Intent.FLIRT:
            return ReasoningStrategy.PLAYFUL_BANTER

        # Commands need tool execution
        if analysis.intent == Intent.COMMAND:
            return ReasoningStrategy.TOOL_CHAIN

        # Tool-capable intents (weather, email, etc.) — route to TOOL_CHAIN
        lower = context.user_message.lower()
        tool_keywords = (
            "weather", "temperature", "forecast", "rain", "sunny",
            "email", "send email", "mail", "write to",
        )
        if analysis.intent == Intent.COMMAND or any(w in lower for w in tool_keywords):
            return ReasoningStrategy.TOOL_CHAIN

        # Questions that might need search
        if analysis.is_question:
            if context.memories and len(context.memories) >= 2:
                return ReasoningStrategy.MEMORY_BASED
            return ReasoningStrategy.SEARCH_REQUIRED

        # Emotional intensity high → emotional support
        if emotional.intensity > 0.7:
            return ReasoningStrategy.EMOTIONAL_SUPPORT

        # Follow-ups and casual chat → memory-based
        if analysis.is_follow_up or analysis.conversation_type.value in ("continuation", "deepening"):
            if context.memories:
                return ReasoningStrategy.MEMORY_BASED

        # Default
        return ReasoningStrategy.DIRECT_RESPONSE

    # ----------------------------------------------------------
    # Confidence assessment
    # ----------------------------------------------------------

    def _assess_confidence(self, context: Context, strategy: ReasoningStrategy) -> float:
        score = 0.5  # baseline

        # More memories → higher confidence
        if context.memories:
            score += min(0.2, len(context.memories) * 0.02)

        # Clear intent → higher confidence
        if context.input_analysis.intent != Intent.UNKNOWN:
            score += 0.1

        # Emotional state available → higher confidence
        if context.emotional_state.mood != "comfortable_quiet":
            score += 0.05

        # High urgency with no context → lower confidence
        if context.input_analysis.urgency.value == "critical" and not context.memories:
            score -= 0.1

        return max(0.1, min(1.0, score))

    # ----------------------------------------------------------
    # Resource decisions
    # ----------------------------------------------------------

    def _needs_memory(self, context: Context, strategy: ReasoningStrategy) -> bool:
        if strategy in (ReasoningStrategy.MEMORY_BASED, ReasoningStrategy.EMOTIONAL_SUPPORT):
            return True
        if context.input_analysis.is_follow_up:
            return True
        return False

    def _needs_search(self, context: Context, strategy: ReasoningStrategy) -> bool:
        return strategy == ReasoningStrategy.SEARCH_REQUIRED

    def _needs_tools(self, context: Context, strategy: ReasoningStrategy) -> bool:
        return strategy == ReasoningStrategy.TOOL_CHAIN

    def _identify_tools(self, context: Context) -> List[str]:
        """Map user intent to available tool names."""
        tools: List[str] = []
        lower = context.user_message.lower()

        if any(w in lower for w in ("weather", "temperature", "forecast", "rain", "sunny")):
            tools.append("get_weather")
        if any(w in lower for w in ("search", "google", "look up", "find out", "what is")):
            tools.append("search_web")
        if any(w in lower for w in ("email", "send email", "mail", "write to")):
            tools.append("send_email")

        return tools

    # ----------------------------------------------------------
    # Reasoning chain
    # ----------------------------------------------------------

    def _build_reasoning_chain(self, context: Context, strategy: ReasoningStrategy) -> List[str]:
        chain: List[str] = []
        analysis = context.input_analysis

        chain.append(f"Intent: {analysis.intent.value}")
        chain.append(f"Sentiment: {analysis.sentiment.value}")
        chain.append(f"Urgency: {analysis.urgency.value}")
        chain.append(f"Strategy: {strategy.value}")

        if analysis.emotional_cues:
            chain.append(f"Emotional cues: {', '.join(analysis.emotional_cues)}")

        if context.memories:
            chain.append(f"Retrieved {len(context.memories)} memories")

        if context.tool_outputs:
            chain.append(f"Tool outputs available: {list(context.tool_outputs.keys())}")

        return chain
