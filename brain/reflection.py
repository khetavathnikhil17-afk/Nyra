"""
Reflection Engine — Post-conversation analysis.

After each exchange, evaluates what happened, what was learned,
and what should be remembered or revisited later.
"""

from __future__ import annotations

import logging
import time
from typing import List, Optional

from brain.exceptions import ReflectionError
from brain.interfaces import (
    BrainResponse,
    Context,
    Intent,
    ReflectionResult,
    Sentiment,
)

logger = logging.getLogger("nyra.brain.reflection")


class ReflectionEngine:
    """Analyzes conversation exchanges for learning and memory extraction."""

    async def reflect(
        self,
        context: Context,
        response: BrainResponse,
    ) -> ReflectionResult:
        """Perform post-conversation reflection."""
        start = time.perf_counter()

        try:
            what_happened = self._describe_exchange(context, response)
            learned = self._extract_learnings(context, response)
            should_store = self._should_store(context, response)
            memory_content = self._extract_memory_content(context) if should_store else None
            importance = self._score_importance(context, response)
            impact = self._score_relationship_impact(context, response)
            reminders = self._identify_reminders(context)
            revisit = self._identify_revisit_topics(context)

            elapsed = (time.perf_counter() - start) * 1000

            return ReflectionResult(
                what_happened=what_happened,
                what_was_learned=learned,
                should_store_memory=should_store,
                memory_content=memory_content,
                importance_score=importance,
                relationship_impact=impact,
                future_reminders=reminders,
                topics_to_revisit=revisit,
                reflection_latency_ms=elapsed,
            )
        except ReflectionError:
            raise
        except Exception as exc:
            raise ReflectionError(
                message=f"Reflection failed: {exc}",
                module="reflection",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # What happened
    # ----------------------------------------------------------

    def _describe_exchange(self, context: Context, response: BrainResponse) -> str:
        """Generate a natural language summary of the exchange."""
        intent = context.input_analysis.intent.value
        sentiment = context.input_analysis.sentiment.value
        mood = context.emotional_state.mood
        msg_len = len(context.user_message.split())

        parts = [f"User {intent}ed with {sentiment} sentiment"]
        parts.append(f"Nyra was in {mood} mood")

        if msg_len > 20:
            parts.append("User shared a detailed message")
        if context.memories:
            parts.append(f"Used {len(context.memories)} memories")
        if response.tool_citations:
            parts.append(f"Used tools: {', '.join(response.tool_citations)}")

        return ". ".join(parts) + "."

    # ----------------------------------------------------------
    # What was learned
    # ----------------------------------------------------------

    def _extract_learnings(self, context: Context, response: BrainResponse) -> List[str]:
        """Extract what was learned from this exchange."""
        learnings: List[str] = []
        analysis = context.input_analysis

        # Learn emotional patterns
        if analysis.emotional_cues:
            learnings.append(f"User expressed emotions: {', '.join(analysis.emotional_cues)}")

        # Learn entity mentions
        if analysis.entities:
            learnings.append(f"User mentioned: {', '.join(analysis.entities)}")

        # Learn from intent
        if analysis.intent == Intent.SEEK_COMFORT:
            learnings.append("User needed emotional support this session")
        elif analysis.intent == Intent.FLIRT:
            learnings.append("User was in a flirtatious mood")
        elif analysis.intent == Intent.ASK_QUESTION:
            learnings.append(f"User asked: {context.user_message[:100]}")

        # Learn from sentiment shift
        if analysis.sentiment in (Sentiment.VERY_NEGATIVE, Sentiment.VERY_POSITIVE):
            learnings.append(f"Strong {analysis.sentiment.value} sentiment detected")

        return learnings

    # ----------------------------------------------------------
    # Should store memory
    # ----------------------------------------------------------

    def _should_store(self, context: Context, response: BrainResponse) -> bool:
        """Decide whether this exchange is worth remembering."""
        analysis = context.input_analysis

        # Always store emotional/comfort exchanges
        if analysis.intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
            return True

        # Store strong sentiments
        if analysis.sentiment in (Sentiment.VERY_POSITIVE, Sentiment.VERY_NEGATIVE):
            return True

        # Store if marked as memory-worthy
        if analysis.memory_worthy:
            return True

        # Store if entities were mentioned (new facts)
        if analysis.entities:
            return True

        # Store if user shared a long message (likely important)
        if len(analysis.raw_text.split()) > 30:
            return True

        return False

    # ----------------------------------------------------------
    # Memory content extraction
    # ----------------------------------------------------------

    def _extract_memory_content(self, context: Context) -> str:
        """Extract a concise memory from the exchange."""
        user_msg = context.user_message
        sentiment = context.input_analysis.sentiment.value
        intent = context.input_analysis.intent.value

        # Keep it concise: first 200 chars + context
        summary = user_msg[:200]
        if len(user_msg) > 200:
            summary += "..."

        return f"[{intent}/{sentiment}] {summary}"

    # ----------------------------------------------------------
    # Importance scoring
    # ----------------------------------------------------------

    def _score_importance(self, context: Context, response: BrainResponse) -> float:
        """Score the importance of this exchange (0.0 - 1.0)."""
        score = 0.2  # baseline

        # Emotional content is more important
        if context.input_analysis.intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
            score += 0.3

        # Strong sentiment increases importance
        if context.input_analysis.sentiment in (Sentiment.VERY_POSITIVE, Sentiment.VERY_NEGATIVE):
            score += 0.2

        # Long messages tend to be more important
        word_count = len(context.user_message.split())
        if word_count > 50:
            score += 0.15
        elif word_count > 20:
            score += 0.05

        # Questions are slightly more important
        if context.input_analysis.is_question:
            score += 0.05

        return min(1.0, score)

    # ----------------------------------------------------------
    # Relationship impact
    # ----------------------------------------------------------

    def _score_relationship_impact(self, context: Context, response: BrainResponse) -> float:
        """Score the relationship impact (-1.0 to 1.0)."""
        sentiment = context.input_analysis.sentiment
        intensity = context.emotional_state.intensity

        base = 0.0

        if sentiment == Sentiment.VERY_POSITIVE:
            base = 0.5
        elif sentiment == Sentiment.POSITIVE:
            base = 0.2
        elif sentiment == Sentiment.VERY_NEGATIVE:
            base = -0.4
        elif sentiment == Sentiment.NEGATIVE:
            base = -0.15

        # High intensity amplifies impact
        return max(-1.0, min(1.0, base * (0.5 + intensity * 0.5)))

    # ----------------------------------------------------------
    # Future reminders / revisit topics
    # ----------------------------------------------------------

    def _identify_reminders(self, context: Context) -> List[str]:
        """Identify things to follow up on later."""
        reminders: List[str] = []
        analysis = context.input_analysis

        if analysis.intent == Intent.SEEK_COMFORT:
            reminders.append("Check in on how user is feeling in next session")

        if analysis.entities:
            reminders.append(f"Follow up on mentioned entities: {', '.join(analysis.entities[:3])}")

        if analysis.sentiment in (Sentiment.VERY_NEGATIVE,):
            reminders.append("User was very negative — be extra warm next session")

        return reminders

    def _identify_revisit_topics(self, context: Context) -> List[str]:
        """Identify topics worth revisiting."""
        topics: List[str] = []
        analysis = context.input_analysis

        if analysis.is_question:
            # The user asked something — might want to follow up
            topics.append(f"Question asked: {context.user_message[:80]}")

        if analysis.emotional_cues:
            topics.append(f"Emotional state: {', '.join(analysis.emotional_cues)}")

        return topics
