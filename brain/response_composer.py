"""
Response Composer — Generates the final BrainResponse from context,
reasoning output, and execution plan.

Delegates text generation to the personality system and applies
emotional bleed. No direct LLM calls — composes from pre-built components.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.exceptions import ResponseCompositionError
from brain.interfaces import (
    BrainResponse,
    Context,
    ExecutionPlan,
    OutputModality,
    PersonalityEngineProtocol,
    ReasoningOutput,
    ReasoningStrategy,
    ResponsePart,
)

logger = logging.getLogger("nyra.brain.response_composer")


class ResponseComposer:
    """Composes the final response from all available context."""

    def __init__(self, *, personality_engine: Optional[PersonalityEngineProtocol] = None) -> None:
        self._personality = personality_engine

    async def compose(
        self,
        context: Context,
        reasoning: ReasoningOutput,
        plan: ExecutionPlan,
        tool_results: Optional[Dict[str, Any]] = None,
    ) -> BrainResponse:
        """Compose the final response."""
        start = time.perf_counter()

        try:
            parts = await self._build_parts(context, reasoning, tool_results)
            emotion_tag = self._determine_emotion_tag(context)
            confidence = self._compute_confidence(context, reasoning)
            citations = self._extract_citations(tool_results)
            metadata = self._build_metadata(context, reasoning)

            elapsed = (time.perf_counter() - start) * 1000

            return BrainResponse(
                parts=parts,
                emotion_tag=emotion_tag,
                confidence=confidence,
                tool_citations=citations,
                metadata=metadata,
                composition_latency_ms=elapsed,
            )
        except ResponseCompositionError:
            raise
        except Exception as exc:
            raise ResponseCompositionError(
                message=f"Response composition failed: {exc}",
                module="response_composer",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # Build response parts
    # ----------------------------------------------------------

    async def _build_parts(
        self,
        context: Context,
        reasoning: ReasoningOutput,
        tool_results: Optional[Dict[str, Any]],
    ) -> List[ResponsePart]:
        """Build the list of response parts."""
        parts: List[ResponsePart] = []

        # Generate text response
        text = await self._generate_text(context, reasoning, tool_results)
        if text:
            parts.append(
                ResponsePart(
                    modality=OutputModality.TEXT,
                    content=text,
                    metadata={"strategy": reasoning.strategy.value},
                )
            )

        return parts

    async def _generate_text(
        self,
        context: Context,
        reasoning: ReasoningOutput,
        tool_results: Optional[Dict[str, Any]],
    ) -> str:
        """Generate text response using personality engine or fallback."""
        if self._personality is not None:
            try:
                from personality.interfaces import PersonalityContext
                personality_ctx = self._build_personality_context(context)
                guidance = await self._personality.get_guidance(personality_ctx)
                return self._shape_response_from_guidance(
                    context, reasoning, guidance, tool_results,
                )
            except Exception as exc:
                logger.warning("Personality engine failed (falling back): %s", exc)

        text = self._fallback_generate(context, reasoning, tool_results)
        hallucination_risk = self._detect_hallucination(
            text, context, reasoning,
        )
        if hallucination_risk:
            logger.warning("Hallucination risk detected in response: %s", hallucination_risk)
        return text

    def _build_personality_context(self, context: Context) -> Any:
        """Build a PersonalityContext from a brain Context."""
        from personality.interfaces import PersonalityContext
        mood = context.emotional_state.mood
        intensity = context.emotional_state.intensity
        intent = context.input_analysis.intent.value
        sentiment = context.input_analysis.sentiment.value
        return PersonalityContext(
            user_message=context.user_message,
            user_id=context.user_id,
            mood=mood,
            emotional_intensity=intensity,
            sentiment=sentiment,
            intent=intent,
            relationship_days=getattr(
                getattr(context, "user_profile", None), "relationship_days", 0,
            ),
            intimacy_level=getattr(
                getattr(context, "user_profile", None), "intimacy_level", 5,
            ),
        )

    def _shape_response_from_guidance(
        self,
        context: Context,
        reasoning: ReasoningOutput,
        guidance: Any,
        tool_results: Optional[Dict[str, Any]],
    ) -> str:
        """Shape a text response informed by BehaviorGuidance."""
        tool_results = tool_results or {}

        if tool_results:
            results_str = ", ".join(f"{k}: {v}" for k, v in tool_results.items())
            return f"Here's what I found: {results_str}"

        depth = getattr(guidance, "depth_level", "moderate")
        approach = getattr(guidance, "emotional_approach", "warm")
        should_humor = getattr(guidance, "should_use_humor", False)
        should_followup = getattr(guidance, "should_ask_followup", True)

        if reasoning.strategy == ReasoningStrategy.EMOTIONAL_SUPPORT:
            if "sad" in context.emotional_state.mood:
                return f"I hear you. That sounds really hard. I'm here."
            if "anxious" in context.emotional_state.mood:
                return f"Hey, it's going to be okay. I'm right here with you."
            return f"Tell me more about what you're feeling."

        if reasoning.strategy == ReasoningStrategy.PLAYFUL_BANTER:
            if should_humor:
                return f"You're something else, you know that?"
            return f"You're something else, you know that?"

        if reasoning.strategy == ReasoningStrategy.MEMORY_BASED:
            if context.memories:
                mem = context.memories[0]
                return f"I remember you mentioning something about that before. {mem.content}"
            return f"Tell me more?"

        intent = context.input_analysis.intent.value
        if intent == "greet":
            return f"Hey! I missed you."
        if intent == "farewell":
            return f"Talk to you soon. Take care of yourself."
        if intent == "ask_question":
            return f"That's a good question. Let me think about that."

        if should_followup:
            return f"How are you feeling about that?"
        return f"I'm listening."

    def _fallback_generate(
        self,
        context: Context,
        reasoning: ReasoningOutput,
        tool_results: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Simple fallback text generation when personality engine is unavailable."""
        mood = context.emotional_state.mood
        intent = context.input_analysis.intent.value
        user_msg = context.user_message
        tool_results = tool_results or {}

        # Strategy-based response templates
        if reasoning.strategy == ReasoningStrategy.EMOTIONAL_SUPPORT:
            if "sad" in mood or "crying" in mood:
                return f"I hear you. That sounds really hard. I'm here."
            if "anxious" in mood or "worried" in mood:
                return f"Hey, it's going to be okay. I'm right here with you."
            return f"Tell me more about what you're feeling."

        if reasoning.strategy == ReasoningStrategy.PLAYFUL_BANTER:
            return f"You're something else, you know that?"

        if reasoning.strategy == ReasoningStrategy.TOOL_CHAIN:
            if tool_results:
                results_str = ", ".join(f"{k}: {v}" for k, v in tool_results.items())
                return f"Here's what I found: {results_str}"
            return f"Let me look into that for you."

        if reasoning.strategy == ReasoningStrategy.SEARCH_REQUIRED:
            return f"I'm looking into that for you."

        if reasoning.strategy == ReasoningStrategy.MEMORY_BASED:
            if context.memories:
                mem = context.memories[0]
                return f"I remember you mentioning something about that before. {mem.content}"
            return f"Tell me more?"

        # Default conversational responses
        if intent == "greet":
            return f"Hey! I missed you."
        if intent == "farewell":
            return f"Talk to you soon. Take care of yourself."
        if intent == "ask_question":
            return f"That's a good question. Let me think about that."

        return f"I'm listening."

    # ----------------------------------------------------------
    # Emotion tag
    # ----------------------------------------------------------

    def _determine_emotion_tag(self, context: Context) -> Optional[str]:
        """Determine the emotion tag for the response."""
        mood = context.emotional_state.mood
        intensity = context.emotional_state.intensity

        if intensity < 0.3:
            return "neutral"
        if "sad" in mood:
            return "compassionate"
        if "happy" in mood or "excited" in mood:
            return "joyful"
        if "angry" in mood:
            return "frustrated"
        if "horny" in mood or "flirty" in mood:
            return "flirty"
        if "sleepy" in mood:
            return "tired"
        if "playful" in mood or "bratty" in mood:
            return "playful"
        return mood

    # ----------------------------------------------------------
    # Confidence
    # ----------------------------------------------------------

    def _compute_confidence(self, context: Context, reasoning: ReasoningOutput) -> float:
        """Compute response confidence score."""
        base = reasoning.confidence

        # Boost if we have memories
        if context.memories:
            base += 0.1

        # Reduce if emotional state is extreme (harder to respond well)
        if context.emotional_state.intensity > 0.8:
            base -= 0.05

        return max(0.1, min(1.0, base))

    # ----------------------------------------------------------
    # Hallucination detection
    # ----------------------------------------------------------

    def _detect_hallucination(
        self,
        text: str,
        context: Context,
        reasoning: ReasoningOutput,
    ) -> Optional[str]:
        """
        Detect potential hallucination in the generated response.

        Checks the response against retrieved memories and tool outputs
        to flag claims that cannot be supported by available context.

        Returns a description of the hallucination risk, or None if none detected.
        """
        if not text:
            return None

        text_lower = text.lower()

        # Check for claims that contradict retrieved memories
        if context.memories:
            for mem in context.memories:
                mem_lower = mem.content.lower()
                # If the response contains a claim that directly contradicts
                # a stored memory, flag it
                if self._has_contradiction(text_lower, mem_lower):
                    return (
                        f"Response contradicts stored memory: "
                        f"'{mem.content[:100]}...'"
                    )

        # Check for claims unsupported by tool results
        if context.tool_outputs:
            tool_content = " ".join(
                str(v) for v in context.tool_outputs.values()
            ).lower()
            # If the response references search results but none were retrieved
            if reasoning.needs_search and not tool_content:
                return "Response references search results but none were retrieved"

        # Check for fabricated entity references
        # (names, places, or facts not in any context)
        if context.memories or context.tool_outputs:
            known_entities: set = set()
            for mem in context.memories:
                known_entities.update(mem.content.lower().split())
            if context.tool_outputs:
                for v in context.tool_outputs.values():
                    known_entities.update(str(v).lower().split())

            text_words = set(text_lower.split())
            # Check if the response references entities not in any known context
            # (only flag if the response is making specific factual claims)
            if reasoning.strategy == ReasoningStrategy.DIRECT_RESPONSE:
                specific_claims = [w for w in text_words if len(w) > 4]
                unknown = set(specific_claims) - known_entities
                if len(unknown) > 3 and len(specific_claims) > 5:
                    return (
                        f"Response contains {len(unknown)} terms "
                        f"not found in any retrieved context"
                    )

        return None

    @staticmethod
    def _has_contradiction(text: str, memory: str) -> bool:
        """Check if text contradicts a memory."""
        text_words = set(text.split())
        memory_words = set(memory.split())

        # Negation patterns that could indicate contradiction
        negations = {"not", "no", "never", "neither", "nobody", "nothing",
                      "nowhere", "nor", "cannot", "can't", "won't", "don't",
                      "doesn't", "didn't", "wasn't", "weren't", "isn't",
                      "aren't", "hasn't", "haven't", "hadn't"}

        # If memory mentions something and the response negates it
        for word in memory_words:
            if word in text_words and len(word) > 3:
                # Check for negation near the word in the text
                words = text.split()
                for i, w in enumerate(words):
                    if w == word and i > 0 and words[i - 1].lower() in negations:
                        return True

        return False

    # ----------------------------------------------------------
    # Citations and metadata
    # ----------------------------------------------------------

    def _extract_citations(self, tool_results: Optional[Dict[str, Any]]) -> List[str]:
        """Extract tool citations from results."""
        if not tool_results:
            return []
        return [f"Source: {tool}" for tool in tool_results.keys()]

    def _build_metadata(self, context: Context, reasoning: ReasoningOutput) -> Dict[str, Any]:
        """Build response metadata."""
        return {
            "strategy": reasoning.strategy.value,
            "mood": context.emotional_state.mood,
            "intensity": context.emotional_state.intensity,
            "intent": context.input_analysis.intent.value,
            "sentiment": context.input_analysis.sentiment.value,
            "memory_count": len(context.memories),
            "confidence": reasoning.confidence,
        }
