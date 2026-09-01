"""
Affective Intelligence Engine — Emotion-Memory Interaction.

Bidirectional influence between emotions and memories:
  - Emotions bias memory retrieval (mood-congruent recall)
  - Retrieved memories influence current emotional state
  - Emotional tags on memories decay over time
  - Significant emotional events create stronger memory-emotion bonds
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from emotion.interfaces import (
    AffectiveConfig,
    EmotionalMemoryInfluence,
    EmotionalMemoryTag,
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    MoodType,
)

logger = logging.getLogger("nyra.emotion.emotion_memory")


# Mood to emotion tag mapping for memory retrieval bias
_MOOD_TAG_BIAS: Dict[MoodType, List[str]] = {
    MoodType.CONTENT: ["joy", "happiness", "comfort", "warmth"],
    MoodType.MELANCHOLY: ["sadness", "loss", "nostalgia", "longing"],
    MoodType.ENERGETIC: ["excitement", "adventure", "energy", "fun"],
    MoodType.CALM: ["peace", "serenity", "trust", "safety"],
    MoodType.ANXIOUS: ["anxiety", "worry", "fear", "uncertainty"],
    MoodType.IRRITABLE: ["frustration", "annoyance", "anger", "tension"],
    MoodType.EUPHORIC: ["joy", "excitement", "love", "elation"],
    MoodType.REFLECTIVE: ["contemplation", "wisdom", "memory", "insight"],
    MoodType.NEUTRAL: [],
}


class EmotionMemorySystem:
    """
    Manages bidirectional emotion-memory interactions.

    Provides:
    - Mood-congruent memory retrieval bias
    - Emotional memory tagging
    - Memory-influenced emotional states
    - Emotional memory decay
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._memory_tags: Dict[str, EmotionalMemoryTag] = {}
        self._user_memories: Dict[str, List[str]] = {}  # user_id -> [memory_ids]

    # ----------------------------------------------------------
    # Memory emotional tagging
    # ----------------------------------------------------------

    def tag_memory(
        self,
        memory_id: str,
        user_id: str,
        emotion_state: EmotionSnapshot,
        emotional_tags: Optional[List[str]] = None,
        significance: Optional[float] = None,
    ) -> EmotionalMemoryTag:
        """
        Tag a memory with emotional metadata.

        Args:
            memory_id: The memory's identifier.
            user_id: The user who formed this memory.
            emotion_state: The emotional state when the memory was formed.
            emotional_tags: Optional emotional labels.
            significance: Optional explicit significance (0.0-1.0).

        Returns:
            The created EmotionalMemoryTag.
        """
        now = time.time()

        # Auto-compute significance from emotion intensity
        if significance is None:
            significance = min(1.0, (
                emotion_state.intensity * 0.4
                + abs(emotion_state.emotion_vector.valence) * 0.3
                + emotion_state.emotion_vector.arousal * 0.3
            ))

        # Auto-generate tags from emotion category
        if emotional_tags is None:
            emotional_tags = self._auto_tag(emotion_state)

        tag = EmotionalMemoryTag(
            memory_id=memory_id,
            valence_at_encoding=emotion_state.emotion_vector.valence,
            arousal_at_encoding=emotion_state.emotion_vector.arousal,
            emotional_significance=significance,
            mood_at_encoding=emotion_state.mood.mood_type.value,
            emotional_tags=emotional_tags,
            created_at=now,
            last_accessed=now,
            access_count=0,
            decay_rate=self._config.emotional_memory_decay,
        )

        self._memory_tags[memory_id] = tag

        # Track per-user
        if user_id not in self._user_memories:
            self._user_memories[user_id] = []
        if memory_id not in self._user_memories[user_id]:
            self._user_memories[user_id].append(memory_id)

        logger.debug(
            "Memory tagged: id=%s valence=%.2f significance=%.2f tags=%s",
            memory_id, tag.valence_at_encoding, tag.emotional_significance, emotional_tags,
        )

        return tag

    def get_memory_tag(self, memory_id: str) -> Optional[EmotionalMemoryTag]:
        """Get the emotional tag for a memory."""
        tag = self._memory_tags.get(memory_id)
        if tag is not None:
            # Apply time decay
            self._apply_decay(tag)
        return tag

    def get_user_memory_tags(self, user_id: str) -> List[EmotionalMemoryTag]:
        """Get all emotional memory tags for a user."""
        memory_ids = self._user_memories.get(user_id, [])
        tags = []
        for mid in memory_ids:
            tag = self._memory_tags.get(mid)
            if tag is not None:
                self._apply_decay(tag)
                tags.append(tag)
        return tags

    # ----------------------------------------------------------
    # Mood-congruent retrieval bias
    # ----------------------------------------------------------

    def compute_retrieval_bias(
        self,
        user_id: str,
        current_mood: MoodType,
        candidate_memory_ids: List[str],
    ) -> List[EmotionalMemoryInfluence]:
        """
        Compute how retrieved memories should influence current emotion.

        Uses mood-congruent recall: memories with similar emotional
        tags to the current mood are boosted.

        Args:
            user_id: The user.
            current_mood: The current mood type.
            candidate_memory_ids: IDs of candidate memories for retrieval.

        Returns:
            List of influences sorted by confidence (highest first).
        """
        mood_tags = set(_MOOD_TAG_BIAS.get(current_mood, []))
        influences: List[EmotionalMemoryInfluence] = []

        for mid in candidate_memory_ids:
            tag = self._memory_tags.get(mid)
            if tag is None:
                continue

            self._apply_decay(tag)

            # Compute mood congruence
            tag_set = set(tag.emotional_tags)
            overlap = len(tag_set & mood_tags)
            total = len(tag_set | mood_tags) if (tag_set | mood_tags) else 1
            congruence = overlap / total if total > 0 else 0.0

            # Influence = significance * congruence * time_factor
            time_factor = self._compute_time_factor(tag)
            confidence = tag.emotional_significance * (0.5 + congruence * 0.5) * time_factor

            if confidence < 0.1:
                continue

            # Compute emotional shifts
            valence_shift = tag.valence_at_encoding * self._config.memory_emotion_weight * confidence
            arousal_shift = tag.arousal_at_encoding * self._config.memory_emotion_weight * confidence * 0.5

            influence = EmotionalMemoryInfluence(
                memory_id=mid,
                valence_shift=valence_shift,
                arousal_shift=arousal_shift,
                emotional_tags=tag.emotional_tags,
                confidence=confidence,
                source="mood_congruent_retrieval",
            )
            influences.append(influence)

            # Update access stats
            tag.last_accessed = time.time()
            tag.access_count += 1

        # Sort by confidence
        influences.sort(key=lambda x: x.confidence, reverse=True)

        return influences

    def compute_emotion_bias_from_memories(
        self,
        influences: List[EmotionalMemoryInfluence],
    ) -> EmotionVector:
        """
        Convert a list of memory influences into an emotion vector offset.

        Args:
            influences: List of emotional memory influences.

        Returns:
            EmotionVector to add to current emotional state.
        """
        if not influences:
            return EmotionVector()

        total_valence = 0.0
        total_arousal = 0.0
        total_weight = 0.0

        for inf in influences[:5]:  # Top 5 influences
            weight = inf.confidence
            total_valence += inf.valence_shift * weight
            total_arousal += inf.arousal_shift * weight
            total_weight += weight

        if total_weight == 0:
            return EmotionVector()

        return EmotionVector(
            valence=total_valence / total_weight,
            arousal=total_arousal / total_weight,
            dominance=0.0,
        )

    # ----------------------------------------------------------
    # Emotion-influenced memory search
    # ----------------------------------------------------------

    def score_memory_relevance(
        self,
        memory_id: str,
        current_emotion: EmotionSnapshot,
    ) -> float:
        """
        Score how relevant a memory is given current emotional state.

        Higher scores for emotionally congruent memories.
        """
        tag = self._memory_tags.get(memory_id)
        if tag is None:
            return 0.0

        self._apply_decay(tag)

        # Emotional distance (closer = more relevant)
        current_vec = current_emotion.emotion_vector
        memory_vec = EmotionVector(
            valence=tag.valence_at_encoding,
            arousal=tag.arousal_at_encoding,
            dominance=0.5,
        )
        distance = current_vec.distance_to(memory_vec)
        proximity = max(0.0, 1.0 - distance)

        # Significance boost
        significance = tag.emotional_significance

        # Time factor (recent memories are more relevant)
        time_factor = self._compute_time_factor(tag)

        return proximity * 0.5 + significance * 0.3 + time_factor * 0.2

    # ----------------------------------------------------------
    # Emotional memory decay
    # ----------------------------------------------------------

    def apply_global_decay(self, user_id: Optional[str] = None) -> int:
        """
        Apply decay to all emotional memory tags.

        Args:
            user_id: If provided, only decay memories for this user.

        Returns:
            Number of memories that were cleaned up (significance dropped to 0).
        """
        cleaned = 0

        if user_id is not None:
            memory_ids = self._user_memories.get(user_id, [])
            for mid in memory_ids:
                tag = self._memory_tags.get(mid)
                if tag is not None:
                    self._apply_decay(tag)
                    if tag.emotional_significance <= 0.01:
                        del self._memory_tags[mid]
                        cleaned += 1
        else:
            for mid in list(self._memory_tags.keys()):
                tag = self._memory_tags[mid]
                self._apply_decay(tag)
                if tag.emotional_significance <= 0.01:
                    del self._memory_tags[mid]
                    cleaned += 1

        return cleaned

    def _apply_decay(self, tag: EmotionalMemoryTag) -> None:
        """Apply time-based decay to a memory tag."""
        now = time.time()
        hours_elapsed = (now - tag.created_at) / 3600.0
        if hours_elapsed <= 0:
            return

        decay = tag.decay_rate * hours_elapsed
        tag.emotional_significance = max(0.0, tag.emotional_significance - decay)

    def _compute_time_factor(self, tag: EmotionalMemoryTag) -> float:
        """Compute a time-based relevance factor (0.0-1.0)."""
        now = time.time()
        hours_elapsed = (now - tag.last_accessed) / 3600.0
        # Exponential decay with 7-day half-life
        return max(0.1, 1.0 - (hours_elapsed / 168.0) * 0.9)

    def _auto_tag(self, emotion_state: EmotionSnapshot) -> List[str]:
        """Auto-generate emotional tags from the emotion state."""
        tags = []
        category = emotion_state.current_emotion

        category_tags = {
            EmotionCategory.JOY: ["joy", "happiness"],
            EmotionCategory.TRUST: ["trust", "safety"],
            EmotionCategory.FEAR: ["fear", "anxiety"],
            EmotionCategory.SURPRISE: ["surprise", "excitement"],
            EmotionCategory.SADNESS: ["sadness", "loss"],
            EmotionCategory.DISGUST: ["disgust", "discomfort"],
            EmotionCategory.ANGER: ["anger", "frustration"],
            EmotionCategory.ANTICIPATION: ["anticipation", "excitement"],
            EmotionCategory.NEUTRAL: [],
        }

        tags.extend(category_tags.get(category, []))

        # Add intensity-based tags
        if emotion_state.intensity > 0.7:
            tags.append("intense")
        elif emotion_state.intensity < 0.2:
            tags.append("subtle")

        # Add valence-based tags
        if emotion_state.emotion_vector.valence > 0.3:
            tags.append("positive")
        elif emotion_state.emotion_vector.valence < -0.3:
            tags.append("negative")

        return tags

    # ----------------------------------------------------------
    # Serialization
    # ----------------------------------------------------------

    def to_dict(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Serialize emotional memory data."""
        if user_id is not None:
            memory_ids = self._user_memories.get(user_id, [])
            tags = {
                mid: self._memory_tags[mid].to_dict()
                for mid in memory_ids
                if mid in self._memory_tags
            }
            return {"user_id": user_id, "tags": tags}

        return {
            "total_tags": len(self._memory_tags),
            "tags": {mid: t.to_dict() for mid, t in self._memory_tags.items()},
        }

    def from_dict(self, data: Dict[str, Any]) -> None:
        """Deserialize emotional memory data."""
        tags_data = data.get("tags", {})
        for mid, tag_data in tags_data.items():
            tag = EmotionalMemoryTag.from_dict(tag_data)
            self._memory_tags[mid] = tag

            # Rebuild user index
            # We don't have user_id in the tag, so we skip this
            # In production, user_id would be stored in the tag
