"""
Quality Analyzer — Automatic quality scoring for conversations.

Evaluates responses across multiple dimensions including empathy, naturalness,
helpfulness, accuracy, memory usage, context awareness, personality consistency,
emotional consistency, reasoning quality, and tool usage.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from brain.interfaces import BrainResponse, Context

logger = logging.getLogger("nyra.brain.quality_analyzer")


class QualityAnalyzer:
    """Analyzes conversation quality across multiple dimensions."""

    async def analyze(
        self,
        context: Context,
        response: BrainResponse,
        reasoning_output: Any = None,
        tool_results: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, float]:
        """Analyze conversation quality and return scores."""
        scores: Dict[str, float] = {}

        scores["empathy"] = self._score_empathy(context, response)
        scores["naturalness"] = self._score_naturalness(context, response)
        scores["helpfulness"] = self._score_helpfulness(context, response)
        scores["accuracy"] = self._score_accuracy(context, response, reasoning_output)
        scores["memory_usage"] = self._score_memory_usage(context, response)
        scores["context_awareness"] = self._score_context_awareness(context, response)
        scores["personality_consistency"] = self._score_personality_consistency(
            context, response
        )
        scores["emotional_consistency"] = self._score_emotional_consistency(
            context, response
        )
        scores["reasoning_quality"] = self._score_reasoning_quality(
            context, response, reasoning_output
        )
        scores["tool_usage"] = self._score_tool_usage(context, response, tool_results)

        avg = sum(scores.values()) / max(len(scores), 1)
        scores["overall"] = round(avg, 2)

        return scores

    def _score_empathy(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if context.input_analysis.intent.value in ("seek_comfort", "emotional_vent"):
            score += 0.3
        if context.emotional_state.intensity > 0.5:
            score += 0.1
        if response.emotion_tag in ("compassionate", "empathetic", "warm"):
            score += 0.1
        return min(1.0, score)

    def _score_naturalness(self, context: Context, response: BrainResponse) -> float:
        score = 0.6
        if response.parts:
            score += 0.1
        if response.confidence > 0.5:
            score += 0.1
        return min(1.0, score)

    def _score_helpfulness(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if response.tool_citations:
            score += 0.2
        if context.memories:
            score += 0.1
        if context.input_analysis.intent.value == "ask_question":
            score += 0.1
        return min(1.0, score)

    def _score_accuracy(
        self,
        context: Context,
        response: BrainResponse,
        reasoning_output: Any = None,
    ) -> float:
        score = 0.6
        if response.tool_citations:
            score += 0.1
        if context.memories:
            score += 0.1
        if response.confidence > 0.7:
            score += 0.1
        if reasoning_output is not None:
            score += min(0.1, reasoning_output.confidence * 0.1)
        return min(1.0, score)

    def _score_memory_usage(self, context: Context, response: BrainResponse) -> float:
        score = 0.4
        if context.memories:
            score += 0.3
        if response.metadata and "memory_count" in response.metadata:
            score += 0.2
        return min(1.0, score)

    def _score_context_awareness(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if context.input_analysis.entities:
            score += 0.1
        if context.input_analysis.emotional_cues:
            score += 0.1
        if context.emotional_state.intensity > 0.3:
            score += 0.1
        return min(1.0, score)

    def _score_personality_consistency(
        self, context: Context, response: BrainResponse
    ) -> float:
        score = 0.6
        if response.metadata:
            score += 0.1
        return min(1.0, score)

    def _score_emotional_consistency(
        self, context: Context, response: BrainResponse
    ) -> float:
        score = 0.5
        if response.emotion_tag and context.emotional_state.mood:
            score += 0.2
        if context.emotional_state.intensity > 0.3:
            score += 0.1
        return min(1.0, score)

    def _score_reasoning_quality(
        self, context: Context, response: BrainResponse, reasoning_output: Any = None
    ) -> float:
        score = 0.5
        if response.confidence > 0.5:
            score += 0.2
        if response.metadata and "strategy" in response.metadata:
            score += 0.1
        if reasoning_output is not None:
            score += min(0.1, reasoning_output.confidence * 0.1)
        return min(1.0, score)

    def _score_tool_usage(
        self,
        context: Context,
        response: BrainResponse,
        tool_results: Optional[Dict[str, Any]] = None,
    ) -> float:
        score = 0.5
        if response.tool_citations:
            score += 0.3
        if tool_results:
            score += 0.1
        return min(1.0, score)