"""
Relationship Engine — Maintains a living relationship profile for every user.

Tracks trust, comfort, emotional safety, familiarity, communication style,
humor compatibility, conversation depth, attachment level, shared experiences,
important milestones, shared traditions, inside jokes, personal values,
motivations, stress patterns, and support preferences.

Relationship values evolve naturally over time based on conversation
frequency, quality, shared history, and emotional support.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.exceptions import RelationshipError
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    RelationshipMetrics,
)

logger = logging.getLogger("nyra.brain.relationship_engine")

_PHASE_NAMES = ["stranger", "acquaintance", "friend", "close_friend", "intimate", "deep_bond"]


class RelationshipEngine:
    """Maintains a living relationship profile for every user."""

    def __init__(self) -> None:
        self._relationships: Dict[str, RelationshipMetrics] = {}
        self._relationship_history: Dict[str, List[Dict[str, float]]] = {}

    async def update_relationship(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        response: Optional[BrainResponse] = None,
        emotional_impact: float = 0.0,
    ) -> RelationshipMetrics:
        """Update relationship metrics based on a conversation."""
        try:
            metrics = self._relationships.get(
                user_id,
                RelationshipMetrics(user_id=user_id),
            )

            old_metrics = dict(
                trust=metrics.trust,
                comfort=metrics.comfort,
                emotional_safety=metrics.emotional_safety,
                familiarity=metrics.familiarity,
                attachment_level=metrics.attachment_level,
                conversation_depth=metrics.conversation_depth,
            )

            self._update_trust(metrics, conversation_analysis, emotional_impact)
            self._update_comfort(metrics, conversation_analysis)
            self._update_emotional_safety(metrics, conversation_analysis)
            self._update_familiarity(metrics, conversation_analysis)
            self._update_communication_style(metrics, conversation_analysis)
            self._update_humor_compatibility(metrics, conversation_analysis)
            self._update_conversation_depth(metrics, conversation_analysis)
            self._update_attachment(metrics, conversation_analysis)
            self._update_shared_experiences(metrics, conversation_analysis)
            self._update_milestones(metrics, conversation_analysis)
            self._update_traditions(metrics, conversation_analysis)
            self._update_inside_jokes(metrics, conversation_analysis)
            self._update_personal_values(metrics, conversation_analysis)
            self._update_motivations(metrics, conversation_analysis)
            self._update_stress_patterns(metrics, conversation_analysis)
            self._update_support_preferences(metrics, conversation_analysis)

            metrics.conversation_count += 1
            metrics.last_interaction = time.time()
            self._update_phase(metrics)

            self._record_change(user_id, old_metrics, metrics)
            self._relationships[user_id] = metrics

            logger.debug(
                "Relationship updated for %s: trust=%.2f comfort=%.2f phase=%s",
                user_id,
                metrics.trust,
                metrics.comfort,
                metrics.relationship_phase,
            )

            return metrics

        except Exception as exc:
            raise RelationshipError(
                message=f"Relationship update failed: {exc}",
                module="relationship_engine",
                cause=exc,
            ) from exc

    async def get_relationship(self, user_id: str) -> RelationshipMetrics:
        """Get the current relationship metrics for a user."""
        return self._relationships.get(
            user_id,
            RelationshipMetrics(user_id=user_id),
        )

    async def get_relationship_history(
        self, user_id: str
    ) -> List[Dict[str, float]]:
        """Get the history of relationship metric changes."""
        return self._relationship_history.get(user_id, [])

    async def reset_relationship(self, user_id: str) -> None:
        """Reset relationship metrics for a user."""
        self._relationships.pop(user_id, None)
        self._relationship_history.pop(user_id, None)

    async def bulk_update(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> RelationshipMetrics:
        """Bulk update relationship metrics."""
        metrics = self._relationships.get(
            user_id,
            RelationshipMetrics(user_id=user_id),
        )
        for key, value in updates.items():
            if hasattr(metrics, key):
                setattr(metrics, key, value)
        self._relationships[user_id] = metrics
        return metrics

    # ----------------------------------------------------------
    # Individual metric updates
    # ----------------------------------------------------------

    def _update_trust(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
        emotional_impact: float,
    ) -> None:
        delta = 0.0

        if analysis.sentiment in ("very_positive", "positive"):
            delta += 0.05
        if analysis.sentiment in ("very_negative", "negative"):
            delta -= 0.03

        if analysis.emotional_state in ("happy", "excited"):
            delta += 0.02
        if analysis.emotional_state in ("sad", "anxious"):
            delta += 0.03

        if analysis.trust_signals:
            delta += 0.08 * len(analysis.trust_signals)

        delta += emotional_impact * 0.1
        delta *= 0.1

        metrics.trust = max(-1.0, min(1.0, metrics.trust + delta))

    def _update_comfort(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        delta = 0.0

        if analysis.sentiment in ("positive", "very_positive"):
            delta += 0.03
        if analysis.intent in ("seek_comfort", "emotional_vent"):
            delta += 0.05

        if analysis.stress_indicators:
            delta -= 0.02

        delta *= 0.15
        metrics.comfort = max(-1.0, min(1.0, metrics.comfort + delta))

    def _update_emotional_safety(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        delta = 0.0

        if analysis.sentiment == "very_negative":
            delta -= 0.05
        elif analysis.sentiment == "negative":
            delta -= 0.02

        if analysis.emotional_state in ("anxious", "sad"):
            delta -= 0.03

        if analysis.sentiment in ("positive", "very_positive"):
            delta += 0.04

        delta *= 0.15
        metrics.emotional_safety = max(-1.0, min(1.0, metrics.emotional_safety + delta))

    def _update_familiarity(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        delta = 0.02

        if analysis.entities:
            delta += 0.03

        if analysis.topics:
            delta += 0.01 * len(analysis.topics)

        delta *= 0.1
        metrics.familiarity = max(0.0, min(1.0, metrics.familiarity + delta))

    def _update_communication_style(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        if metrics.conversation_count > 50:
            if metrics.humor_compatibility > 0.7:
                metrics.communication_style = "playful"
            elif metrics.conversation_depth > 0.6:
                metrics.communication_style = "deep"

    def _update_humor_compatibility(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        if any(kw in analysis.user_message.lower() for kw in ["joke", "funny", "laugh", "haha", "lol"]):
            if analysis.sentiment in ("positive", "very_positive"):
                metrics.humor_compatibility = min(1.0, metrics.humor_compatibility + 0.03)
            else:
                metrics.humor_compatibility = max(0.0, metrics.humor_compatibility - 0.02)

    def _update_conversation_depth(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        word_count = len(analysis.user_message.split())
        delta = 0.0

        if word_count > 50:
            delta += 0.05
        elif word_count > 20:
            delta += 0.02

        if analysis.entities:
            delta += 0.02

        if analysis.stress_indicators:
            delta += 0.01 * len(analysis.stress_indicators)

        delta *= 0.1
        metrics.conversation_depth = max(0.0, min(1.0, metrics.conversation_depth + delta))

    def _update_attachment(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        delta = 0.0

        if analysis.sentiment in ("very_positive", "positive"):
            delta += 0.02

        if analysis.relationship_keywords:
            delta += 0.03 * len(analysis.relationship_keywords)

        if analysis.emotional_state in ("sad", "anxious"):
            delta += 0.05

        delta *= 0.1
        metrics.attachment_level = max(0.0, min(1.0, metrics.attachment_level + delta))

    def _update_shared_experiences(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        if analysis.entities or analysis.memory_keywords:
            metrics.shared_experiences += 1

    def _update_milestones(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        for kw in analysis.milestone_keywords:
            if kw not in metrics.important_milestones:
                metrics.important_milestones.append(kw)

    def _update_traditions(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        for kw in analysis.timeline_keywords:
            if "tradition" in kw.lower() or "daily" in kw.lower() or "weekly" in kw.lower():
                if kw not in metrics.shared_traditions:
                    metrics.shared_traditions.append(kw)

    def _update_inside_jokes(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower()
        if "remember when" in msg_lower or "that time" in msg_lower:
            joke = analysis.user_message[:100]
            if joke not in metrics.inside_jokes:
                metrics.inside_jokes.append(joke)

    def _update_personal_values(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        for kw in analysis.relationship_keywords:
            if kw in ("love", "trust", "family", "honesty", "loyalty", "growth", "authenticity"):
                if kw not in metrics.personal_values:
                    metrics.personal_values.append(kw)

    def _update_motivations(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        for goal in analysis.goals_mentioned:
            if goal not in metrics.motivations:
                metrics.motivations.append(goal)

    def _update_stress_patterns(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        for indicator in analysis.stress_indicators:
            if indicator not in metrics.stress_patterns:
                metrics.stress_patterns.append(indicator)

    def _update_support_preferences(
        self,
        metrics: RelationshipMetrics,
        analysis: ConversationAnalysis,
    ) -> None:
        if analysis.intent == "seek_comfort":
            if "listening" not in metrics.support_preferences:
                metrics.support_preferences.append("listening")
        if analysis.intent == "ask_question":
            if "information" not in metrics.support_preferences:
                metrics.support_preferences.append("information")
        if analysis.sentiment == "very_negative":
            if "empathy" not in metrics.support_preferences:
                metrics.support_preferences.append("empathy")

    def _update_phase(self, metrics: RelationshipMetrics) -> None:
        avg_metric = (
            metrics.trust + metrics.comfort + metrics.emotional_safety +
            metrics.familiarity + metrics.attachment_level + metrics.conversation_depth
        ) / 6.0

        if avg_metric >= 0.85:
            metrics.relationship_phase = "deep_bond"
        elif avg_metric >= 0.7:
            metrics.relationship_phase = "intimate"
        elif avg_metric >= 0.55:
            metrics.relationship_phase = "close_friend"
        elif avg_metric >= 0.35:
            metrics.relationship_phase = "friend"
        elif avg_metric >= 0.15:
            metrics.relationship_phase = "acquaintance"
        else:
            metrics.relationship_phase = "stranger"

    def _record_change(
        self,
        user_id: str,
        old_metrics: Dict[str, float],
        new_metrics: RelationshipMetrics,
    ) -> None:
        if user_id not in self._relationship_history:
            self._relationship_history[user_id] = []

        self._relationship_history[user_id].append({
            **old_metrics,
            "timestamp": time.time(),
        })

        if len(self._relationship_history[user_id]) > 100:
            self._relationship_history[user_id] = (
                self._relationship_history[user_id][-100:]
            )