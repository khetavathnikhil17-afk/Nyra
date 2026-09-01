"""
Brain Module — State Carryover.

Manages carryover of emotional, personality, and relationship state
across conversation segments. Ensures continuity when conversation
history is compressed or summarized.

Features:
- Emotion carryover (mood, intensity, emotional arc)
- Personality carryover (style, behavior guidance, adaptation)
- Relationship carryover (trust, intimacy, shared context)
- State merging across segments
- Decay and recovery over time
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.interfaces import EmotionalState, UserProfile

logger = logging.getLogger("nyra.brain.carryover")


# ============================================================
# Data structures
# ============================================================


@dataclass
class EmotionCarryover:
    """Emotional state carried over from previous segments."""
    mood: str
    intensity: float
    valence: float  # -1.0 (negative) to 1.0 (positive)
    arousal: float  # 0.0 (calm) to 1.0 (excited)
    dominance: float  # 0.0 (submissive) to 1.0 (dominant)
    emotional_arc: List[str]  # Recent emotional trajectory
    decay_rate: float = 0.1  # How fast emotion decays per segment
    created_at: float = field(default_factory=time.time)

    @property
    def is_active(self) -> bool:
        """Check if emotion is still active (not decayed)."""
        age_segments = (time.time() - self.created_at) / 300  # 5 min per segment
        return self.intensity * (1 - self.decay_rate) ** age_segments > 0.1

    def decay(self, segments: int = 1) -> EmotionCarryover:
        """Apply decay over segments."""
        decayed_intensity = self.intensity * (1 - self.decay_rate) ** segments
        return EmotionCarryover(
            mood=self.mood,
            intensity=max(0.0, decayed_intensity),
            valence=self.valence,
            arousal=self.arousal,
            dominance=self.dominance,
            emotional_arc=self.emotional_arc,
            decay_rate=self.decay_rate,
            created_at=self.created_at,
        )

    def to_context_string(self) -> str:
        """Serialize to compact context string."""
        parts = [f"Mood: {self.mood.replace('_', ' ')}"]
        if self.intensity > 0.5:
            parts.append(f"Intensity: {self.intensity:.1f}")
        if self.emotional_arc and len(self.emotional_arc) > 1:
            parts.append(f"Emotional arc: {' -> '.join(self.emotional_arc[-3:])}")
        return " | ".join(parts)


@dataclass
class PersonalityCarryover:
    """Personality guidance carried over from previous segments."""
    communication_style: str  # e.g., "warm", "formal", "playful"
    depth_level: str  # e.g., "shallow", "moderate", "deep"
    humor_appetite: float  # 0.0-1.0
    formality_level: float  # 0.0-1.0
    adaptiveness_score: float  # How much personality has adapted
    learned_preferences: Dict[str, Any]  # Adapted behaviors
    created_at: float = field(default_factory=time.time)

    def to_context_string(self) -> str:
        """Serialize to compact context string."""
        parts = [f"Style: {self.communication_style}"]
        parts.append(f"Depth: {self.depth_level}")
        if self.humor_appetite > 0.6:
            parts.append("Enjoys humor")
        if self.formality_level < 0.3:
            parts.append("Casual tone")
        return " | ".join(parts)


@dataclass
class RelationshipCarryover:
    """Relationship state carried over from previous segments."""
    phase: str  # e.g., "stranger", "acquaintance", "friend", "close_friend", "intimate"
    trust_level: float  # 0.0-1.0
    intimacy_level: float  # 0.0-1.0
    shared_experiences: int
    inside_jokes: List[str]
    key_milestones: List[str]
    conversation_count: int
    affection_terms: List[str]
    created_at: float = field(default_factory=time.time)

    def to_context_string(self) -> str:
        """Serialize to compact context string."""
        parts = [f"Relationship: {self.phase.replace('_', ' ')}"]
        if self.trust_level > 0.7:
            parts.append("High trust")
        if self.inside_jokes:
            parts.append(f"Shared {len(self.inside_jokes)} inside jokes")
        if self.key_milestones:
            parts.append(f"Milestone: {self.key_milestones[-1]}")
        return " | ".join(parts)


@dataclass
class CarryoverState:
    """Complete carryover state from previous conversation segments."""
    emotion: Optional[EmotionCarryover]
    personality: Optional[PersonalityCarryover]
    relationship: Optional[RelationshipCarryover]
    key_facts: List[str]  # Important facts carried forward
    unresolved_topics: List[str]  # Topics to revisit
    segment_count: int  # How many segments have been processed
    total_turns: int  # Total turns in conversation
    created_at: float = field(default_factory=time.time)

    def to_context_string(self) -> str:
        """Serialize to compact context string for LLM injection."""
        parts = []

        if self.emotion and self.emotion.is_active:
            parts.append(self.emotion.to_context_string())

        if self.personality:
            parts.append(self.personality.to_context_string())

        if self.relationship:
            parts.append(self.relationship.to_context_string())

        if self.key_facts:
            parts.append("Key facts: " + "; ".join(self.key_facts[:3]))

        if self.unresolved_topics:
            parts.append(f"Unresolved: {', '.join(self.unresolved_topics[:3])}")

        parts.append(f"Conversation context: {self.total_turns} turns across {self.segment_count} segments")

        return "\n".join(parts)


# ============================================================
# Carryover Manager
# ============================================================


class CarryoverManager:
    """
    Manages state carryover across conversation segments.

    Extracts and preserves emotional, personality, and relationship
    state when conversation history is compressed or summarized.
    """

    # Maximum facts to carry over
    MAX_KEY_FACTS: int = 10
    # Maximum unresolved topics
    MAX_UNRESOLVED_TOPICS: int = 5
    # Maximum inside jokes
    MAX_INSIDE_JOKES: int = 10

    def __init__(self) -> None:
        self._state: Dict[str, CarryoverState] = {}  # user_id -> state

    def get_state(self, user_id: str) -> Optional[CarryoverState]:
        """Get carryover state for a user."""
        return self._state.get(user_id)

    def set_state(self, user_id: str, state: CarryoverState) -> None:
        """Set carryover state for a user."""
        self._state[user_id] = state

    async def extract_from_context(
        self,
        user_id: str,
        emotional_state: Optional[EmotionalState] = None,
        user_profile: Optional[UserProfile] = None,
        conversation_history: Optional[List[Any]] = None,
        personality_guidance: Optional[Dict[str, Any]] = None,
    ) -> CarryoverState:
        """
        Extract carryover state from current context.

        Called before conversation compression to preserve state.
        """
        # Extract emotion
        emotion = self._extract_emotion(emotional_state)

        # Extract personality
        personality = self._extract_personality(personality_guidance)

        # Extract relationship
        relationship = self._extract_relationship(user_profile, conversation_history)

        # Extract key facts
        key_facts = self._extract_key_facts(conversation_history or [])

        # Extract unresolved topics
        unresolved = self._extract_unresolved_topics(conversation_history or [])

        # Get existing state for merging
        existing = self._state.get(user_id)

        # Merge with existing
        if existing:
            emotion = self._merge_emotion(existing.emotion, emotion)
            personality = self._merge_personality(existing.personality, personality)
            relationship = self._merge_relationship(existing.relationship, relationship)
            key_facts = self._merge_facts(existing.key_facts, key_facts)
            unresolved = self._merge_unresolved(existing.unresolved_topics, unresolved)
            segment_count = existing.segment_count + 1
            total_turns = existing.total_turns + (len(conversation_history) if conversation_history else 0)
        else:
            segment_count = 1
            total_turns = len(conversation_history) if conversation_history else 0

        state = CarryoverState(
            emotion=emotion,
            personality=personality,
            relationship=relationship,
            key_facts=key_facts,
            unresolved_topics=unresolved,
            segment_count=segment_count,
            total_turns=total_turns,
        )

        self._state[user_id] = state
        return state

    async def apply_to_context(
        self,
        user_id: str,
        emotional_state: EmotionalState,
        user_profile: UserProfile,
    ) -> tuple[EmotionalState, UserProfile]:
        """
        Apply carryover state to current context.

        Called after conversation compression to restore state.
        """
        state = self._state.get(user_id)
        if not state:
            return emotional_state, user_profile

        # Apply emotion carryover
        if state.emotion and state.emotion.is_active:
            emotional_state.mood = state.emotion.mood
            emotional_state.intensity = state.emotion.intensity

        # Apply relationship carryover
        if state.relationship:
            if hasattr(user_profile, "intimacy_level"):
                user_profile.intimacy_level = int(state.relationship.intimacy_level * 10)

        return emotional_state, user_profile

    # ----------------------------------------------------------
    # Extraction helpers
    # ----------------------------------------------------------

    def _extract_emotion(
        self, state: Optional[EmotionalState],
    ) -> Optional[EmotionCarryover]:
        """Extract emotion carryover from emotional state."""
        if not state:
            return None

        # Determine valence from mood
        mood_lower = state.mood.lower() if state.mood else ""
        valence = 0.0
        if any(w in mood_lower for w in ["happy", "excited", "love", "joy"]):
            valence = 0.7
        elif any(w in mood_lower for w in ["sad", "angry", "upset", "frustrated"]):
            valence = -0.5
        elif any(w in mood_lower for w in ["calm", "peaceful", "relaxed"]):
            valence = 0.3

        # Arousal from intensity
        arousal = state.intensity

        return EmotionCarryover(
            mood=state.mood,
            intensity=state.intensity,
            valence=valence,
            arousal=arousal,
            dominance=0.5,
            emotional_arc=[state.mood] if state.mood else [],
        )

    def _extract_personality(
        self, guidance: Optional[Dict[str, Any]],
    ) -> Optional[PersonalityCarryover]:
        """Extract personality carryover from guidance."""
        if not guidance:
            return None

        return PersonalityCarryover(
            communication_style=guidance.get("style", "warm"),
            depth_level=guidance.get("depth", "moderate"),
            humor_appetite=guidance.get("humor", 0.5),
            formality_level=guidance.get("formality", 0.3),
            adaptiveness_score=guidance.get("adaptiveness", 0.5),
            learned_preferences=guidance.get("preferences", {}),
        )

    def _extract_relationship(
        self,
        profile: Optional[UserProfile],
        history: Optional[List[Any]],
    ) -> Optional[RelationshipCarryover]:
        """Extract relationship carryover from profile and history."""
        if not profile:
            return None

        # Determine phase from relationship_days
        days = getattr(profile, "relationship_days", 0) or 0
        if days > 90:
            phase = "intimate"
        elif days > 30:
            phase = "close_friend"
        elif days > 7:
            phase = "friend"
        elif days > 0:
            phase = "acquaintance"
        else:
            phase = "stranger"

        # Extract inside jokes from history
        inside_jokes = []
        if history:
            for turn in history[-50:]:  # Check last 50 turns
                content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
                if not content and isinstance(turn, dict):
                    content = turn.get("content", "")
                if content and any(kw in content.lower() for kw in ["haha", "lol", "joke", "funny"]):
                    if len(inside_jokes) < self.MAX_INSIDE_JOKES:
                        inside_jokes.append(content[:50])

        return RelationshipCarryover(
            phase=phase,
            trust_level=min(1.0, days / 60),
            intimacy_level=min(1.0, days / 90),
            shared_experiences=days,
            inside_jokes=inside_jokes,
            key_milestones=[],
            conversation_count=getattr(profile, "sessions_count", 0) or 0,
            affection_terms=[],
        )

    def _extract_key_facts(self, history: List[Any]) -> List[str]:
        """Extract key facts from conversation history."""
        facts = []
        for turn in history:
            content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
            if not content and isinstance(turn, dict):
                content = turn.get("content", "")

            if not content:
                continue

            # Look for factual statements
            if any(kw in content.lower() for kw in [
                "my name is", "i am", "i work", "i live", "i have",
                "my favorite", "i need", "i want", "remember",
            ]):
                fact = content[:100].strip()
                if fact and fact not in facts and len(facts) < self.MAX_KEY_FACTS:
                    facts.append(fact)

        return facts

    def _extract_unresolved_topics(self, history: List[Any]) -> List[str]:
        """Extract topics that need follow-up."""
        topics = []
        for turn in history[-20:]:  # Check last 20 turns
            content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
            if not content and isinstance(turn, dict):
                content = turn.get("content", "")

            if not content:
                continue

            # Look for questions or unresolved items
            if "?" in content or any(kw in content.lower() for kw in [
                "what do you think", "how about", "should we", "let's talk about",
            ]):
                topic = content[:80].strip()
                if topic and topic not in topics and len(topics) < self.MAX_UNRESOLVED_TOPICS:
                    topics.append(topic)

        return topics

    # ----------------------------------------------------------
    # Merging helpers
    # ----------------------------------------------------------

    def _merge_emotion(
        self,
        existing: Optional[EmotionCarryover],
        new: Optional[EmotionCarryover],
    ) -> Optional[EmotionCarryover]:
        """Merge emotion carryover states."""
        if not existing:
            return new
        if not new:
            return existing.decay(1)

        # New emotion takes priority if more intense
        if new.intensity >= existing.intensity:
            return new

        # Blend emotions
        blend = 0.3  # How much new emotion influences existing
        return EmotionCarryover(
            mood=new.mood if new.intensity > 0.5 else existing.mood,
            intensity=max(existing.intensity * 0.8, new.intensity),
            valence=existing.valence * (1 - blend) + new.valence * blend,
            arousal=existing.arousal * (1 - blend) + new.arousal * blend,
            dominance=existing.dominance,
            emotional_arc=existing.emotional_arc + [new.mood],
            decay_rate=existing.decay_rate,
        )

    def _merge_personality(
        self,
        existing: Optional[PersonalityCarryover],
        new: Optional[PersonalityCarryover],
    ) -> Optional[PersonalityCarryover]:
        """Merge personality carryover states."""
        if not existing:
            return new
        if not new:
            return existing

        # Personality changes slowly, blend
        blend = 0.2
        return PersonalityCarryover(
            communication_style=new.communication_style if new.adaptiveness_score > 0.5 else existing.communication_style,
            depth_level=existing.depth_level,
            humor_appetite=existing.humor_appetite * (1 - blend) + new.humor_appetite * blend,
            formality_level=existing.formality_level * (1 - blend) + new.formality_level * blend,
            adaptiveness_score=max(existing.adaptiveness_score, new.adaptiveness_score),
            learned_preferences={**existing.learned_preferences, **new.learned_preferences},
        )

    def _merge_relationship(
        self,
        existing: Optional[RelationshipCarryover],
        new: Optional[RelationshipCarryover],
    ) -> Optional[RelationshipCarryover]:
        """Merge relationship carryover states."""
        if not existing:
            return new
        if not new:
            return existing

        # Relationship progresses forward, take max values
        return RelationshipCarryover(
            phase=new.phase,  # Always take newer phase
            trust_level=max(existing.trust_level, new.trust_level),
            intimacy_level=max(existing.intimacy_level, new.intimacy_level),
            shared_experiences=max(existing.shared_experiences, new.shared_experiences),
            inside_jokes=list(set(existing.inside_jokes + new.inside_jokes))[-self.MAX_INSIDE_JOKES:],
            key_milestones=list(set(existing.key_milestones + new.key_milestones)),
            conversation_count=max(existing.conversation_count, new.conversation_count),
            affection_terms=list(set(existing.affection_terms + new.affection_terms)),
        )

    def _merge_facts(
        self,
        existing: List[str],
        new: List[str],
    ) -> List[str]:
        """Merge key facts, deduplicating."""
        combined = list(existing)
        for fact in new:
            if fact not in combined:
                combined.append(fact)
        return combined[-self.MAX_KEY_FACTS:]

    def _merge_unresolved(
        self,
        existing: List[str],
        new: List[str],
    ) -> List[str]:
        """Merge unresolved topics, deduplicating."""
        combined = list(existing)
        for topic in new:
            if topic not in combined:
                combined.append(topic)
        return combined[-self.MAX_UNRESOLVED_TOPICS:]
