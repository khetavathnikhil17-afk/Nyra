"""
Reflection Engine — Post-conversation analysis and self-improvement.

Analyzes completed conversations to evaluate accuracy, emotional appropriateness,
memory retrieval, and learning opportunities. Generates structured reflection
objects that feed into the Learning Engine, Memory Manager, and Relationship
Manager.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.exceptions import ReflectionError
from brain.interfaces import (
    BrainResponse,
    Context,
    Intent,
    ReflectionResult,
    Sentiment,
    Urgency,
)
from personality.interfaces import PersonalityContext

logger = logging.getLogger("nyra.brain.reflection_engine")


class ReflectionEngine:
    """Analyzes completed conversations for learning, memory, and improvement."""

    async def reflect(
        self,
        context: Context,
        response: BrainResponse,
    ) -> ReflectionResult:
        """Perform comprehensive post-conversation reflection."""
        start = time.perf_counter()

        try:
            conversation_summary = self._summarize_conversation(context, response)
            success_score = self._compute_success_score(context, response)
            confidence = self._compute_reflection_confidence(context, response)
            mistakes = self._detect_mistakes(context, response)
            knowledge = self._extract_knowledge_gained(context, response)
            preferences = self._discover_preferences(context, response)
            relationship_changes = self._compute_relationship_changes(context, response)
            emotion_changes = self._compute_emotion_changes(context, response)
            memory_candidates = self._identify_memory_candidates(context, response)
            follow_ups = self._generate_follow_up_suggestions(context, response)
            future_reminders = self._identify_future_reminders(context, response)
            hallucination_risk = self._assess_hallucination_risk(context, response)
            improvements = self._generate_improvement_suggestions(context, response)
            quality_scores = self._compute_quality_scores(context, response)
            learning_recs = self._generate_learning_recommendations(context, response)
            recurring = self._detect_recurring_mistakes(context, response)
            should_forget = self._should_forget(context, response)
            forget_candidates = self._identify_forget_candidates(context, response)

            elapsed = (time.perf_counter() - start) * 1000

            return ReflectionResult(
                what_happened=self._describe_exchange(context, response),
                what_was_learned=knowledge,
                should_store_memory=len(memory_candidates) > 0 or len(preferences) > 0,
                memory_content=self._extract_memory_content(context, memory_candidates),
                importance_score=self._score_importance(context, response),
                relationship_impact=relationship_changes.get("overall", 0.0),
                future_reminders=future_reminders,
                topics_to_revisit=follow_ups,
                reflection_latency_ms=elapsed,
                conversation_summary=conversation_summary,
                success_score=success_score,
                confidence=confidence,
                mistakes_detected=mistakes,
                knowledge_gained=knowledge,
                preferences_discovered=preferences,
                relationship_changes=relationship_changes,
                emotion_changes=emotion_changes,
                memory_candidates=memory_candidates,
                follow_up_suggestions=follow_ups,
                future_reminders_extended=future_reminders,
                hallucination_risk=hallucination_risk,
                improvement_suggestions=improvements,
                quality_scores=quality_scores,
                learning_recommendations=learning_recs,
                correction_priority=self._compute_correction_priority(mistakes, recurring),
                recurring_mistakes=recurring,
                tool_usage_correct=self._check_tool_usage(context, response),
                could_have_answered_better=self._could_have_better(context, response),
                misunderstood_user=self._check_misunderstanding(context, response),
                retrieved_correct_memories=self._check_memory_retrieval(context, response),
                trust_change=relationship_changes.get("trust", 0.0),
                attachment_change=relationship_changes.get("attachment", 0.0),
                new_preference=len(preferences) > 0,
                should_forget=should_forget,
                forget_candidates=forget_candidates,
                empathy_score=quality_scores.get("empathy", 0.0),
                naturalness_score=quality_scores.get("naturalness", 0.0),
                helpfulness_score=quality_scores.get("helpfulness", 0.0),
                accuracy_score=quality_scores.get("accuracy", 0.0),
                memory_usage_score=quality_scores.get("memory_usage", 0.0),
                context_awareness_score=quality_scores.get("context_awareness", 0.0),
                personality_consistency_score=quality_scores.get("personality_consistency", 0.0),
                emotional_consistency_score=quality_scores.get("emotional_consistency", 0.0),
                reasoning_quality_score=quality_scores.get("reasoning_quality", 0.0),
                tool_usage_score=quality_scores.get("tool_usage", 0.0),
                overall_conversation_quality=quality_scores.get("overall", 0.0),
            )
        except ReflectionError:
            raise
        except Exception as exc:
            raise ReflectionError(
                message=f"Reflection failed: {exc}",
                module="reflection_engine",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # Conversation summary
    # ----------------------------------------------------------

    def _summarize_conversation(
        self, context: Context, response: BrainResponse
    ) -> str:
        """Generate a structured conversation summary."""
        intent = context.input_analysis.intent.value
        sentiment = context.input_analysis.sentiment.value
        mood = context.emotional_state.mood
        msg = context.user_message[:200]
        parts = [
            f"User {intent}ed with {sentiment} sentiment",
            f"Nyra responded in {mood} mode",
            f"User message: {msg}",
        ]
        if response.tool_citations:
            parts.append(f"Tools used: {', '.join(response.tool_citations)}")
        if context.memories:
            parts.append(f"Retrieved {len(context.memories)} memories")
        return ". ".join(parts) + "."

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
    # Success scoring
    # ----------------------------------------------------------

    def _compute_success_score(self, context: Context, response: BrainResponse) -> float:
        """Compute overall success score for the exchange (0.0 - 1.0)."""
        score = 0.5

        # Boost for having memories
        if context.memories:
            score += 0.1

        # Boost for tool usage when needed
        if response.tool_citations:
            score += 0.05

        # Boost for high urgency
        if context.input_analysis.urgency == Urgency.HIGH:
            score += 0.05
        elif context.input_analysis.urgency == Urgency.CRITICAL:
            score += 0.1

        # Penalize for extreme emotional intensity (harder to respond well)
        if context.emotional_state.intensity > 0.8:
            score -= 0.05

        return max(0.0, min(1.0, score))

    def _compute_reflection_confidence(
        self, context: Context, response: BrainResponse
    ) -> float:
        """Compute confidence in the reflection analysis."""
        confidence = 0.6

        if context.memories:
            confidence += 0.1
        if context.input_analysis.entities:
            confidence += 0.05
        if response.tool_citations:
            confidence += 0.05
        if context.input_analysis.emotional_cues:
            confidence += 0.05

        return max(0.0, min(1.0, confidence))

    # ----------------------------------------------------------
    # Mistake detection
    # ----------------------------------------------------------

    def _detect_mistakes(self, context: Context, response: BrainResponse) -> List[str]:
        """Detect potential mistakes in the response."""
        mistakes: List[str] = []

        if context.input_analysis.intent == Intent.ASK_QUESTION:
            if not response.tool_citations and not context.memories:
                mistakes.append("Answered a question without supporting evidence")

        if context.emotional_state.intensity > 0.7 and response.confidence < 0.3:
            mistakes.append("Low confidence response during high emotional intensity")

        if context.input_analysis.sentiment.value in ("very_negative", "negative"):
            if "sad" not in context.emotional_state.mood and "anxious" not in context.emotional_state.mood:
                if response.emotion_tag == "neutral":
                    mistakes.append("Neutral response to negative user sentiment")

        if not context.memories and context.input_analysis.intent == Intent.SHARE_EXPERIENCE:
            mistakes.append("Did not reference user's shared experience")

        return mistakes

    # ----------------------------------------------------------
    # Knowledge gained
    # ----------------------------------------------------------

    def _extract_knowledge_gained(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Extract what Nyra learned from this exchange."""
        knowledge: List[str] = []
        analysis = context.input_analysis

        if analysis.entities:
            knowledge.append(f"Learned entity: {', '.join(analysis.entities)}")

        if analysis.emotional_cues:
            knowledge.append(f"User emotional cues: {', '.join(analysis.emotional_cues)}")

        if analysis.intent == Intent.SEEK_COMFORT:
            knowledge.append("User sought emotional support")
        elif analysis.intent == Intent.FLIRT:
            knowledge.append("User was in a flirtatious mood")
        elif analysis.intent == Intent.SHARE_EXPERIENCE:
            knowledge.append("User shared a personal experience")

        if analysis.sentiment.value in ("very_positive", "very_negative"):
            knowledge.append(f"Strong {analysis.sentiment.value} sentiment detected")

        return knowledge

    # ----------------------------------------------------------
    # Preference discovery
    # ----------------------------------------------------------

    def _discover_preferences(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Discover new user preferences from the exchange."""
        preferences: List[str] = []
        analysis = context.input_analysis

        if analysis.intent == Intent.SHARE_EXPERIENCE and analysis.entities:
            preferences.append(f"User mentioned preference for: {', '.join(analysis.entities[:3])}")

        if analysis.sentiment == Sentiment.VERY_POSITIVE and context.memories:
            preferences.append("User showed strong positive reaction to a topic")

        if analysis.intent == Intent.CASUAL_CHAT and len(context.user_message.split()) > 30:
            preferences.append("User engaged in detailed casual conversation — topic interest")

        return preferences

    # ----------------------------------------------------------
    # Relationship changes
    # ----------------------------------------------------------

    def _compute_relationship_changes(
        self, context: Context, response: BrainResponse
    ) -> Dict[str, float]:
        """Compute changes in relationship metrics."""
        changes: Dict[str, float] = {}
        sentiment = context.input_analysis.sentiment
        intensity = context.emotional_state.intensity

        trust_delta = 0.0
        attachment_delta = 0.0

        if sentiment == Sentiment.VERY_POSITIVE:
            trust_delta = 0.1 * intensity
            attachment_delta = 0.08 * intensity
        elif sentiment == Sentiment.POSITIVE:
            trust_delta = 0.05 * intensity
            attachment_delta = 0.03 * intensity
        elif sentiment == Sentiment.VERY_NEGATIVE:
            trust_delta = -0.15 * intensity
            attachment_delta = -0.1 * intensity
        elif sentiment == Sentiment.NEGATIVE:
            trust_delta = -0.08 * intensity
            attachment_delta = -0.05 * intensity

        changes["trust"] = max(-1.0, min(1.0, trust_delta))
        changes["attachment"] = max(-1.0, min(1.0, attachment_delta))
        changes["overall"] = (trust_delta + attachment_delta) / 2

        return changes

    # ----------------------------------------------------------
    # Emotion changes
    # ----------------------------------------------------------

    def _compute_emotion_changes(
        self, context: Context, response: BrainResponse
    ) -> Dict[str, float]:
        """Compute changes in emotional state."""
        changes: Dict[str, float] = {}
        mood = context.emotional_state.mood
        intensity = context.emotional_state.intensity

        changes["mood"] = intensity
        changes["mood_label"] = 1.0 if mood in ("happy", "excited") else (-1.0 if mood in ("sad", "angry") else 0.0)

        return changes

    # ----------------------------------------------------------
    # Memory candidates
    # ----------------------------------------------------------

    def _identify_memory_candidates(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Identify potential memory candidates from the exchange."""
        candidates: List[str] = []
        analysis = context.input_analysis

        if analysis.entities:
            for entity in analysis.entities[:5]:
                candidates.append(f"Entity: {entity}")

        if analysis.intent == Intent.SHARE_EXPERIENCE:
            candidates.append(f"Shared experience: {context.user_message[:100]}")

        if analysis.sentiment in (Sentiment.VERY_POSITIVE, Sentiment.VERY_NEGATIVE):
            candidates.append(f"Strong sentiment exchange: {analysis.sentiment.value}")

        if analysis.memory_worthy:
            candidates.append("Marked as memory-worthy by input analyzer")

        return candidates

    # ----------------------------------------------------------
    # Follow-up suggestions
    # ----------------------------------------------------------

    def _generate_follow_up_suggestions(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Generate follow-up suggestions for future conversations."""
        suggestions: List[str] = []
        analysis = context.input_analysis

        if analysis.intent == Intent.ASK_QUESTION:
            suggestions.append(f"Follow up on question: {context.user_message[:80]}")

        if analysis.emotional_cues:
            suggestions.append(f"Check on user's emotional state: {', '.join(analysis.emotional_cues[:3])}")

        if analysis.entities:
            suggestions.append(f"Continue discussion about: {', '.join(analysis.entities[:3])}")

        if context.memories:
            suggestions.append(f"Reference previous memory: {context.memories[0].content[:80]}")

        return suggestions

    # ----------------------------------------------------------
    # Future reminders
    # ----------------------------------------------------------

    def _identify_future_reminders(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Identify things to remember for future sessions."""
        reminders: List[str] = []
        analysis = context.input_analysis

        if analysis.intent == Intent.SEEK_COMFORT:
            reminders.append("Check in on how user is feeling in next session")

        if analysis.entities:
            reminders.append(f"Follow up on mentioned entities: {', '.join(analysis.entities[:3])}")

        if analysis.sentiment == Sentiment.VERY_NEGATIVE:
            reminders.append("User was very negative — be extra warm next session")

        if analysis.intent == Intent.FLIRT:
            reminders.append("User was in flirtatious mood — maintain playful tone")

        return reminders

    # ----------------------------------------------------------
    # Forget candidates
    # ----------------------------------------------------------

    def _should_forget(self, context: Context, response: BrainResponse) -> bool:
        """Determine if any memories should be forgotten."""
        analysis = context.input_analysis

        if analysis.intent == Intent.TEST_BOUNDARY:
            return True

        if context.emotional_state.intensity < 0.2 and not context.memories:
            return True

        return False

    def _identify_forget_candidates(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Identify memories that should be forgotten."""
        candidates: List[str] = []

        if context.input_analysis.intent == Intent.TEST_BOUNDARY:
            candidates.append("Boundary test content — may not be worth retaining")

        if not context.memories and context.input_analysis.sentiment == Sentiment.NEUTRAL:
            candidates.append("Neutral exchange with no prior memories — low retention value")

        return candidates

    # ----------------------------------------------------------
    # Hallucination risk
    # ----------------------------------------------------------

    def _assess_hallucination_risk(
        self, context: Context, response: BrainResponse
    ) -> float:
        """Assess the risk of hallucination in the response."""
        risk = 0.1

        if not context.memories and context.input_analysis.intent == Intent.ASK_QUESTION:
            risk += 0.2

        if not response.tool_citations and context.input_analysis.intent in (
            Intent.ASK_QUESTION, Intent.SHARE_EXPERIENCE
        ):
            risk += 0.15

        if context.emotional_state.intensity > 0.8:
            risk += 0.1

        return max(0.0, min(1.0, risk))

    # ----------------------------------------------------------
    # Improvement suggestions
    # ----------------------------------------------------------

    def _generate_improvement_suggestions(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Generate suggestions for improving future responses."""
        suggestions: List[str] = []

        if not context.memories and context.input_analysis.intent in (
            Intent.SHARE_EXPERIENCE, Intent.ASK_QUESTION
        ):
            suggestions.append("Consider retrieving relevant memories before responding")

        if not response.tool_citations and context.input_analysis.intent == Intent.ASK_QUESTION:
            suggestions.append("Consider using tools to gather more information")

        if context.emotional_state.intensity > 0.7 and response.confidence < 0.5:
            suggestions.append("Increase confidence when user is emotionally intense")

        if response.emotion_tag == "neutral" and context.input_analysis.sentiment.value in (
            "very_negative", "negative"
        ):
            suggestions.append("Adjust emotional tone to match user's sentiment")

        return suggestions

    # ----------------------------------------------------------
    # Quality scores
    # ----------------------------------------------------------

    def _compute_quality_scores(
        self, context: Context, response: BrainResponse
    ) -> Dict[str, float]:
        """Compute quality scores across multiple dimensions."""
        scores: Dict[str, float] = {}

        scores["empathy"] = self._score_empathy(context, response)
        scores["naturalness"] = self._score_naturalness(context, response)
        scores["helpfulness"] = self._score_helpfulness(context, response)
        scores["accuracy"] = self._score_accuracy(context, response)
        scores["memory_usage"] = self._score_memory_usage(context, response)
        scores["context_awareness"] = self._score_context_awareness(context, response)
        scores["personality_consistency"] = self._score_personality_consistency(context, response)
        scores["emotional_consistency"] = self._score_emotional_consistency(context, response)
        scores["reasoning_quality"] = self._score_reasoning_quality(context, response)
        scores["tool_usage"] = self._score_tool_usage(context, response)

        avg = sum(scores.values()) / max(len(scores), 1)
        scores["overall"] = round(avg, 2)

        return scores

    def _score_empathy(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if context.input_analysis.intent == Intent.SEEK_COMFORT:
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
        if context.input_analysis.intent == Intent.ASK_QUESTION:
            score += 0.1
        return min(1.0, score)

    def _score_accuracy(self, context: Context, response: BrainResponse) -> float:
        score = 0.6
        if response.tool_citations:
            score += 0.1
        if context.memories:
            score += 0.1
        if response.confidence > 0.7:
            score += 0.1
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

    def _score_reasoning_quality(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if response.confidence > 0.5:
            score += 0.2
        if response.metadata and "strategy" in response.metadata:
            score += 0.1
        return min(1.0, score)

    def _score_tool_usage(self, context: Context, response: BrainResponse) -> float:
        score = 0.5
        if response.tool_citations:
            score += 0.3
        if context.input_analysis.intent in (Intent.ASK_QUESTION, Intent.SHARE_EXPERIENCE):
            score += 0.1
        return min(1.0, score)

    # ----------------------------------------------------------
    # Learning recommendations
    # ----------------------------------------------------------

    def _generate_learning_recommendations(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Generate learning recommendations based on the reflection."""
        recs: List[str] = []

        if not context.memories and context.input_analysis.intent == Intent.SHARE_EXPERIENCE:
            recs.append("Improve memory retrieval for experience-sharing intents")

        if not response.tool_citations and context.input_analysis.intent == Intent.ASK_QUESTION:
            recs.append("Improve tool usage for question-answering intents")

        if response.emotion_tag == "neutral" and context.input_analysis.sentiment.value in (
            "very_negative", "negative"
        ):
            recs.append("Improve emotional tone matching for negative sentiment")

        return recs

    # ----------------------------------------------------------
    # Recurring mistakes
    # ----------------------------------------------------------

    def _detect_recurring_mistakes(
        self, context: Context, response: BrainResponse
    ) -> List[str]:
        """Detect mistakes that may be recurring."""
        recurring: List[str] = []

        if not context.memories and context.input_analysis.intent == Intent.SHARE_EXPERIENCE:
            recurring.append("Frequently missing memory retrieval for experience sharing")

        if not response.tool_citations and context.input_analysis.intent == Intent.ASK_QUESTION:
            recurring.append("Frequently not using tools for question answering")

        return recurring

    # ----------------------------------------------------------
    # Tool usage check
    # ----------------------------------------------------------

    def _check_tool_usage(self, context: Context, response: BrainResponse) -> bool:
        """Check if tools were used correctly."""
        if context.input_analysis.intent in (Intent.ASK_QUESTION, Intent.SHARE_EXPERIENCE):
            return len(response.tool_citations) > 0 or len(context.memories) > 0
        return True

    # ----------------------------------------------------------
    # Could have answered better
    # ----------------------------------------------------------

    def _could_have_better(self, context: Context, response: BrainResponse) -> bool:
        """Check if the response could have been better."""
        if response.confidence < 0.4:
            return True
        if not context.memories and context.input_analysis.intent == Intent.SHARE_EXPERIENCE:
            return True
        if not response.tool_citations and context.input_analysis.intent == Intent.ASK_QUESTION:
            return True
        return False

    # ----------------------------------------------------------
    # Misunderstanding check
    # ----------------------------------------------------------

    def _check_misunderstanding(self, context: Context, response: BrainResponse) -> bool:
        """Check if Nyra misunderstood the user."""
        if context.input_analysis.intent == Intent.ASK_QUESTION and response.confidence < 0.3:
            return True
        if context.emotional_state.intensity > 0.8 and response.emotion_tag == "neutral":
            return True
        return False

    # ----------------------------------------------------------
    # Memory retrieval check
    # ----------------------------------------------------------

    def _check_memory_retrieval(self, context: Context, response: BrainResponse) -> bool:
        """Check if relevant memories were retrieved."""
        if context.input_analysis.intent in (Intent.SHARE_EXPERIENCE, Intent.ASK_QUESTION):
            return len(context.memories) > 0
        return True

    # ----------------------------------------------------------
    # Memory content extraction
    # ----------------------------------------------------------

    def _extract_memory_content(
        self, context: Context, memory_candidates: List[str]
    ) -> str:
        """Extract memory content from the exchange."""
        if memory_candidates:
            return memory_candidates[0]
        return context.user_message[:200]

    # ----------------------------------------------------------
    # Importance scoring
    # ----------------------------------------------------------

    def _score_importance(self, context: Context, response: BrainResponse) -> float:
        """Score the importance of this exchange (0.0 - 1.0)."""
        score = 0.2

        if context.input_analysis.intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
            score += 0.3

        if context.input_analysis.sentiment in (Sentiment.VERY_POSITIVE, Sentiment.VERY_NEGATIVE):
            score += 0.2

        word_count = len(context.user_message.split())
        if word_count > 50:
            score += 0.15
        elif word_count > 20:
            score += 0.05

        if context.input_analysis.is_question:
            score += 0.05

        return min(1.0, score)

    # ----------------------------------------------------------
    # Correction priority
    # ----------------------------------------------------------

    def _compute_correction_priority(
        self, mistakes: List[str], recurring: List[str]
    ) -> float:
        """Compute correction priority based on mistakes and recurring issues."""
        priority = len(mistakes) * 0.2 + len(recurring) * 0.3
        return min(1.0, priority)