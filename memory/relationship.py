"""
Memory Intelligence Layer — Relationship Engine.

Tracks the evolution of the Nyra–user relationship:
shared experiences, trust, inside jokes, important dates,
personal milestones, conversation frequency, and bond strength.
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional

from memory.interfaces import (
    MemoryRecord,
    RelationshipPhase,
    RelationshipState,
)

logger = logging.getLogger("nyra.memory.relationship")


# ============================================================
# Phase transition thresholds
# ============================================================

_PHASE_THRESHOLDS = {
    RelationshipPhase.STRANGER: 0.0,
    RelationshipPhase.ACQUAINTANCE: 0.1,
    RelationshipPhase.FRIEND: 0.3,
    RelationshipPhase.CLOSE_FRIEND: 0.5,
    RelationshipPhase.INTIMATE: 0.7,
    RelationshipPhase.DEEP_BOND: 0.85,
}

# Keywords that signal relationship-building moments
_BOND_KEYWORDS = {
    "love", "trust", "safe", "comfort", "home", "always",
    "together", "shared", "bond", "connection", "understand",
    "appreciate", "grateful", "cherish", "miss", "need you",
}

_INSIDE_JOKES_KEYWORDS = {
    "remember when", "inside joke", "our thing", "you always",
    "that time", "just like before", "like we said",
}

_DATE_KEYWORDS = {
    "birthday", "anniversary", "holiday", "christmas", "new year",
    "valentine", "mother's day", "father's day", "thanksgiving",
    "wedding", "graduation", "promotion",
}

_MILESTONE_KEYWORDS = {
    "achieved", "graduated", "promoted", "married", "moved",
    "bought", "launched", "started", "completed", "won",
    "first time", "milestone", "breakthrough",
}


class RelationshipEngine:
    """
    Tracks and evolves the Nyra–user relationship.

    Analyzes conversation patterns, emotional exchanges, and
    shared history to maintain an accurate relationship model.
    """

    async def analyze_exchange(
        self,
        state: RelationshipState,
        user_message: str,
        response_text: str,
        sentiment: str = "neutral",
        emotional_intensity: float = 0.0,
    ) -> RelationshipState:
        """
        Analyze a conversation exchange and update relationship state.

        Args:
            state: Current relationship state.
            user_message: What the user said.
            response_text: Nyra's response.
            sentiment: Sentiment of user message.
            emotional_intensity: Emotional intensity (0.0–1.0).
        """
        lower = user_message.lower()

        # Update conversation metrics
        state.conversation_count += 1
        state.last_interaction = time.time()

        # Detect shared experiences
        if self._is_shared_experience(lower):
            state.shared_experiences += 1

        # Detect inside jokes
        joke = self._detect_inside_joke(lower)
        if joke and joke not in state.inside_jokes:
            state.inside_jokes.append(joke)

        # Detect important dates
        date = self._detect_important_date(lower)
        if date:
            state.important_dates[date] = time.strftime("%Y-%m-%d")

        # Detect milestones
        milestone = self._detect_milestone(lower)
        if milestone and milestone not in state.milestones:
            state.milestones.append(milestone)

        # Detect affection terms
        if self._is_affectionate(lower):
            term = self._extract_affection_term(lower)
            if term and term not in state.affection_terms_used:
                state.affection_terms_used.append(term)

        # Update trust and intimacy
        state.trust_level = self._update_trust(state, sentiment, emotional_intensity)
        state.intimacy_level = self._update_intimacy(state, lower, emotional_intensity)

        # Evaluate phase transition
        state.phase = self._evaluate_phase(state)

        logger.debug(
            "Relationship: phase=%s, trust=%.2f, intimacy=%.2f, bond=%.2f",
            state.phase.value, state.trust_level,
            state.intimacy_level, state.bond_strength,
        )

        return state

    # ----------------------------------------------------------
    # Detection methods
    # ----------------------------------------------------------

    def _is_shared_experience(self, lower: str) -> bool:
        """Check if the message describes a shared experience."""
        shared_signals = {"we ", "us ", "our ", "together", "both of us"}
        return any(s in lower for s in shared_signals)

    def _detect_inside_joke(self, lower: str) -> Optional[str]:
        """Detect and extract an inside joke reference."""
        for marker in _INSIDE_JOKES_KEYWORDS:
            if marker in lower:
                # Extract surrounding context as the joke
                idx = lower.index(marker)
                start = max(0, idx - 20)
                end = min(len(lower), idx + len(marker) + 40)
                return lower[start:end].strip()
        return None

    def _detect_important_date(self, lower: str) -> Optional[str]:
        """Detect mention of an important date."""
        for keyword in _DATE_KEYWORDS:
            if keyword in lower:
                return keyword
        return None

    def _detect_milestone(self, lower: str) -> Optional[str]:
        """Detect a personal milestone."""
        for keyword in _MILESTONE_KEYWORDS:
            if keyword in lower:
                idx = lower.index(keyword)
                start = max(0, idx - 10)
                end = min(len(lower), idx + len(keyword) + 30)
                return lower[start:end].strip()
        return None

    def _is_affectionate(self, lower: str) -> bool:
        """Check if the message contains affection."""
        affection_signals = {
            "love you", "miss you", "you're the best",
            "you're amazing", "you mean a lot", "thank you for",
            "i appreciate you", "you make me happy",
        }
        return any(s in lower for s in affection_signals)

    def _extract_affection_term(self, lower: str) -> Optional[str]:
        """Extract the affection term used."""
        terms = {
            "love you": "love",
            "miss you": "miss",
            "you're the best": "best",
            "you're amazing": "amazing",
        }
        for phrase, term in terms.items():
            if phrase in lower:
                return term
        return None

    # ----------------------------------------------------------
    # Trust and intimacy updates
    # ----------------------------------------------------------

    def _update_trust(
        self,
        state: RelationshipState,
        sentiment: str,
        intensity: float,
    ) -> float:
        """Update trust level based on exchange."""
        delta = 0.0

        # Positive exchanges build trust
        if sentiment in ("positive", "very_positive"):
            delta += 0.02
        elif sentiment in ("negative", "very_negative"):
            delta -= 0.01  # Negative sentiment slightly reduces trust

        # High emotional intensity when sharing builds trust
        if intensity > 0.7:
            delta += 0.03

        # Affection builds trust
        # (checked by caller passing signal)

        new_trust = max(0.0, min(1.0, state.trust_level + delta))
        return new_trust

    def _update_intimacy(
        self,
        state: RelationshipState,
        lower: str,
        intensity: float,
    ) -> float:
        """Update intimacy level based on exchange."""
        delta = 0.0

        # Emotional sharing increases intimacy
        if intensity > 0.6:
            delta += 0.02

        # Vulnerability signals increase intimacy
        vulnerability = {"i feel", "i'm scared", "i'm worried",
                         "i need help", "i'm struggling", "honestly"}
        if any(v in lower for v in vulnerability):
            delta += 0.03

        # Bond keywords increase intimacy
        if any(k in lower for k in _BOND_KEYWORDS):
            delta += 0.02

        new_intimacy = max(0.0, min(1.0, state.intimacy_level + delta))
        return new_intimacy

    # ----------------------------------------------------------
    # Phase evaluation
    # ----------------------------------------------------------

    def _evaluate_phase(self, state: RelationshipState) -> RelationshipPhase:
        """Evaluate and potentially transition the relationship phase."""
        bond = state.bond_strength

        current_phase = state.phase
        current_value = list(RelationshipPhase).index(current_phase)

        # Find the highest phase the bond strength supports
        best_phase = RelationshipPhase.STRANGER
        for phase, threshold in _PHASE_THRESHOLDS.items():
            if bond >= threshold:
                best_phase = phase

        # Only allow forward progression (no demotion)
        best_value = list(RelationshipPhase).index(best_phase)
        if best_value > current_value:
            logger.info(
                "Relationship progressed: %s -> %s",
                current_phase.value, best_phase.value,
            )
            return best_phase

        return current_phase
