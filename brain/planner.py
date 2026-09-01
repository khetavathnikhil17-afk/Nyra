"""
Planner — Generates ordered execution plans from reasoning output.

Decides what steps are needed and in what order, handling both
single-step and multi-step workflows.
"""

from __future__ import annotations

import logging
import time
from typing import List

from brain.exceptions import PlanningError
from brain.interfaces import (
    Context,
    ExecutionPlan,
    Intent,
    PlanStep,
    PlanStepType,
    ReasoningOutput,
    ReasoningStrategy,
)

logger = logging.getLogger("nyra.brain.planner")


class Planner:
    """Creates execution plans from reasoning output."""

    DEFAULT_TIMEOUT_MS: float = 5000.0
    PIPELINE_TIMEOUT_MS: float = 30000.0

    async def create_plan(
        self,
        context: Context,
        reasoning: ReasoningOutput,
    ) -> ExecutionPlan:
        """Generate an ordered execution plan."""
        start = time.perf_counter()

        try:
            steps = self._build_steps(context, reasoning)
            elapsed = (time.perf_counter() - start) * 1000
            logger.debug("Plan created: %d steps in %.1fms", len(steps), elapsed)

            return ExecutionPlan(
                steps=steps,
                total_timeout_ms=self.PIPELINE_TIMEOUT_MS,
                strategy=reasoning.strategy,
            )
        except PlanningError:
            raise
        except Exception as exc:
            raise PlanningError(
                message=f"Planning failed: {exc}",
                module="planner",
                cause=exc,
            ) from exc

    def _build_steps(self, context: Context, reasoning: ReasoningOutput) -> List[PlanStep]:
        """Build ordered steps based on reasoning output."""
        steps: List[PlanStep] = []
        order = 0

        # Step 1: Retrieve memory if needed
        if reasoning.needs_memory:
            steps.append(
                PlanStep(
                    step_type=PlanStepType.RETRIEVE_MEMORY,
                    description="Retrieve relevant memories for context",
                    parameters={
                        "query": context.user_message,
                        "user_id": context.user_id,
                        "limit": 10,
                    },
                    order=order,
                    timeout_ms=self.DEFAULT_TIMEOUT_MS,
                    required=True,
                )
            )
            order += 1

        # Step 2: Execute tools if needed
        if reasoning.needs_tools and reasoning.tool_names:
            for tool_name in reasoning.tool_names:
                params = self._extract_tool_params(tool_name, context)
                steps.append(
                    PlanStep(
                        step_type=PlanStepType.CALL_TOOL,
                        description=f"Call tool: {tool_name}",
                        parameters={"tool_name": tool_name, **params},
                        order=order,
                        timeout_ms=10000.0,
                        required=True,
                    )
                )
                order += 1

        # Step 3: Web search if needed
        if reasoning.needs_search:
            steps.append(
                PlanStep(
                    step_type=PlanStepType.CALL_TOOL,
                    description="Search the web for information",
                    parameters={
                        "tool_name": "search_web",
                        "query": context.user_message,
                    },
                    order=order,
                    timeout_ms=10000.0,
                    required=True,
                )
            )
            order += 1

        # Step 4: Think / reason about the response
        steps.append(
            PlanStep(
                step_type=PlanStepType.THINK,
                description="Generate response based on context and strategy",
                parameters={
                    "strategy": reasoning.strategy.value,
                    "confidence": reasoning.confidence,
                },
                order=order,
                timeout_ms=15000.0,
                required=True,
            )
        )
        order += 1

        # Step 5: Respond
        steps.append(
            PlanStep(
                step_type=PlanStepType.RESPOND,
                description="Compose and deliver final response",
                parameters={"modality": "text"},
                order=order,
                timeout_ms=5000.0,
                required=True,
            )
        )
        order += 1

        # Step 6: Store memory if the input was memory-worthy
        if context.input_analysis.memory_worthy:
            steps.append(
                PlanStep(
                    step_type=PlanStepType.STORE_MEMORY,
                    description="Extract and store important information",
                    parameters={
                        "user_id": context.user_id,
                        "content": context.user_message,
                        "importance": self._estimate_importance(context),
                    },
                    order=order,
                    timeout_ms=5000.0,
                    required=False,
                )
            )
            order += 1

        # Step 7: Update emotional state
        steps.append(
            PlanStep(
                step_type=PlanStepType.UPDATE_STATE,
                description="Update emotional state based on conversation",
                parameters={
                    "user_id": context.user_id,
                    "mood_shift": self._estimate_mood_shift(context),
                },
                order=order,
                timeout_ms=2000.0,
                required=False,
            )
        )

        return steps

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    def _extract_tool_params(self, tool_name: str, context: Context) -> dict:
        """Extract parameters for a specific tool from context."""
        lower = context.user_message.lower()

        if tool_name == "get_weather":
            # Try to extract city name (simple heuristic)
            words = context.user_message.split()
            city_words = [w for w in words if w[0:1].isupper() and len(w) > 2]
            city = city_words[0] if city_words else "current location"
            return {"city": city}

        if tool_name == "search_web":
            return {"query": context.user_message}

        if tool_name == "send_email":
            return {
                "to_email": "",
                "subject": "",
                "message": context.user_message,
            }

        return {}

    def _estimate_importance(self, context: Context) -> float:
        """Estimate memory importance for storage."""
        score = 0.3
        sentiment = context.input_analysis.sentiment
        intent = context.input_analysis.intent

        if sentiment.value in ("very_positive", "very_negative"):
            score += 0.3
        elif sentiment.value in ("positive", "negative"):
            score += 0.15

        if intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
            score += 0.2
        if len(context.user_message.split()) > 30:
            score += 0.1

        return min(1.0, score)

    def _estimate_mood_shift(self, context: Context) -> float:
        """Estimate how much mood should shift (positive = up, negative = down)."""
        sentiment = context.input_analysis.sentiment
        mapping = {
            "very_negative": -0.3,
            "negative": -0.15,
            "neutral": 0.0,
            "positive": 0.15,
            "very_positive": 0.3,
        }
        return mapping.get(sentiment.value, 0.0)
