"""
Affective Intelligence Engine — Central Coordinator.

The EmotionEngine coordinates all emotion subsystems and provides
the interface the Brain Orchestrator and other systems expect.

It does NOT generate responses — it provides emotional context
that enhances consistency and depth of all interactions.

Enhanced with:
  - Negation-aware sentiment processing
  - Mood carryover across conversations
  - Emotion-memory interaction
  - Conversation context influence
  - Adaptive regulation
  - Emotional realism evaluation
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional

from emotion.context import (
    build_brain_emotional_state,
    build_emotion_metadata,
    build_mood_label,
    build_personality_emotion_context,
)
from emotion.emotion_memory import EmotionMemorySystem
from emotion.evaluation import EmotionalRealismEvaluator
from emotion.interfaces import (
    AffectiveConfig,
    AdaptationMode,
    ConversationContext,
    EmotionCategory,
    EmotionInteraction,
    EmotionSnapshot,
    EmotionVector,
    MoodType,
    NegationResult,
    RegulationAction,
    RelationshipPhase,
)
from emotion.mood import MoodEngine
from emotion.regulation import EmotionRegulator
from emotion.relationship import RelationshipEmotionEngine
from emotion.state import EmotionalStateManager
from emotion.transitions import TransitionEngine

logger = logging.getLogger("nyra.emotion.engine")


# ============================================================
# Negation-aware sentiment processing
# ============================================================

_NEGATION_WORDS = {
    "not", "no", "never", "neither", "nobody", "nothing",
    "nowhere", "nor", "cannot", "can't", "won't", "don't",
    "doesn't", "didn't", "wasn't", "weren't", "isn't",
    "aren't", "hasn't", "haven't", "hadn't", "wouldn't",
    "shouldn't", "couldn't", "barely", "hardly", "scarcely",
    "seldom", "rarely",
}

_INTENSIFIERS = {
    "very": 1.3, "extremely": 1.5, "incredibly": 1.5,
    "absolutely": 1.4, "totally": 1.3, "completely": 1.3,
    "really": 1.2, "so": 1.2, "super": 1.3, "highly": 1.3,
    "deeply": 1.3, "utterly": 1.4, "perfectly": 1.3,
    "quite": 1.1, "rather": 1.1, "particularly": 1.2,
    "especially": 1.3, "remarkably": 1.3, "ensely": 1.2,
}

_DIMINISHERS = {
    "slightly": 0.5, "barely": 0.4, "hardly": 0.4,
    "somewhat": 0.6, "a bit": 0.6, "a little": 0.6,
    "kind of": 0.6, "sort of": 0.6, "marginally": 0.5,
    "faintly": 0.4, "vaguely": 0.5, "mildly": 0.6,
}


class EmotionEngine:
    """
    Central emotional intelligence coordinator for Nyra.

    Provides the interface the Brain Orchestrator expects:
        - get_state(user_id) → EmotionSnapshot
        - update_state(user_id, interaction) → EmotionSnapshot
        - get_snapshot(user_id) → EmotionSnapshot

    Internally coordinates:
        - EmotionalStateManager: core emotion state
        - MoodEngine: persistent mood
        - TransitionEngine: smooth transitions
        - EmotionRegulator: stability and recovery
        - RelationshipEmotionEngine: relationship influence
        - EmotionMemorySystem: emotion-memory interaction
        - EmotionalRealismEvaluator: quality metrics
    """

    def __init__(
        self,
        *,
        config: Optional[AffectiveConfig] = None,
        state_manager: Optional[EmotionalStateManager] = None,
        mood_engine: Optional[MoodEngine] = None,
        transition_engine: Optional[TransitionEngine] = None,
        regulator: Optional[EmotionRegulator] = None,
        relationship_engine: Optional[RelationshipEmotionEngine] = None,
        emotion_memory: Optional[EmotionMemorySystem] = None,
        evaluator: Optional[EmotionalRealismEvaluator] = None,
    ) -> None:
        self._config = config or AffectiveConfig()
        self._state_manager = state_manager or EmotionalStateManager(self._config)
        self._mood_engine = mood_engine or MoodEngine(self._config)
        self._transition_engine = transition_engine or TransitionEngine(self._config)
        self._regulator = regulator or EmotionRegulator(self._config)
        self._relationship_engine = relationship_engine or RelationshipEmotionEngine(
            self._config,
        )
        self._emotion_memory = emotion_memory or EmotionMemorySystem(self._config)
        self._evaluator = evaluator or EmotionalRealismEvaluator()
        self._ready = False

    # ----------------------------------------------------------
    # Properties for direct subsystem access
    # ----------------------------------------------------------

    @property
    def state_manager(self) -> EmotionalStateManager:
        return self._state_manager

    @property
    def mood_engine(self) -> MoodEngine:
        return self._mood_engine

    @property
    def transition_engine(self) -> TransitionEngine:
        return self._transition_engine

    @property
    def regulator(self) -> EmotionRegulator:
        return self._regulator

    @property
    def relationship_engine(self) -> RelationshipEmotionEngine:
        return self._relationship_engine

    @property
    def emotion_memory(self) -> EmotionMemorySystem:
        return self._emotion_memory

    @property
    def evaluator(self) -> EmotionalRealismEvaluator:
        return self._evaluator

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def initialize(self) -> None:
        """Initialize the emotion engine."""
        self._ready = True
        logger.info("EmotionEngine initialized")

    async def shutdown(self) -> None:
        """Shut down the emotion engine."""
        self._ready = False
        logger.info("EmotionEngine shut down")

    @property
    def is_ready(self) -> bool:
        return self._ready

    # ----------------------------------------------------------
    # Core interface (duck-typed for ContextEngine)
    # ----------------------------------------------------------

    async def get_state(self, user_id: str) -> EmotionSnapshot:
        """
        Get the current emotional state for a user.

        This is the primary interface expected by the ContextEngine.
        It returns an EmotionSnapshot which can be converted to
        brain.interfaces.EmotionalState via build_brain_emotional_state().
        """
        return self._state_manager.get_state(user_id)

    async def update_state(
        self,
        user_id: str,
        interaction: EmotionInteraction,
    ) -> EmotionSnapshot:
        """
        Update emotional state based on an interaction.

        This is the main processing method. It:
        1. Processes the interaction into emotional changes
        2. Applies transitions for smooth evolution
        3. Updates mood
        4. Applies regulation
        5. Returns the updated state
        """
        start = time.perf_counter()

        # Get current state
        current = self._state_manager.get_state(user_id)

        # 1. Process negation-aware sentiment
        negation_result = self._process_negation(interaction)

        # 2. Compute emotional deltas from interaction (with negation adjustment)
        valence_delta, arousal_delta, intensity_delta = (
            self._compute_interaction_deltas(current, interaction, negation_result)
        )

        # 3. Apply memory influence
        memory_influence = self._apply_memory_influence(
            user_id, current, interaction,
        )
        valence_delta += memory_influence.valence
        arousal_delta += memory_influence.arousal

        # 4. Compute target state
        target_vector = EmotionVector(
            valence=current.emotion_vector.valence + valence_delta,
            arousal=current.emotion_vector.arousal + arousal_delta,
            dominance=current.emotion_vector.dominance,
        )
        target_category = target_vector.category

        # 5. Apply smooth transition
        if self._transition_engine.should_apply_transition(
            current.current_emotion, target_category,
        ):
            new_vector = self._transition_engine.compute_transition(
                current.emotion_vector,
                target_vector,
                current.current_emotion,
                target_category,
            )
        else:
            new_vector = target_vector

        # 6. Clamp values
        new_vector.valence = max(
            self._config.min_valence,
            min(self._config.max_valence, new_vector.valence),
        )
        new_vector.arousal = max(
            self._config.min_arousal,
            min(self._config.max_arousal, new_vector.arousal),
        )
        new_vector.dominance = max(0.0, min(1.0, new_vector.dominance))

        # 7. Apply relationship bias (with repair awareness)
        rel_bias = self._relationship_engine.get_emotion_bias(user_id)
        new_vector.valence += rel_bias.valence
        new_vector.arousal += rel_bias.arousal
        new_vector.dominance += rel_bias.dominance

        # 8. Apply mood influence
        mood_influence = self._mood_engine.get_mood_influence_on_vector(user_id)
        mood_weight = self._config.mood_influence_weight
        new_vector.valence += mood_influence.valence * mood_weight
        new_vector.arousal += mood_influence.arousal * mood_weight

        # 9. Re-clamp after influences
        new_vector.valence = max(
            self._config.min_valence,
            min(self._config.max_valence, new_vector.valence),
        )
        new_vector.arousal = max(
            self._config.min_arousal,
            min(self._config.max_arousal, new_vector.arousal),
        )

        # 10. Update state
        current.emotion_vector = new_vector
        current.current_emotion = new_vector.category
        current.intensity = max(
            self._config.min_intensity,
            min(self._config.max_intensity, current.intensity + intensity_delta),
        )

        # 11. Update auxiliary states
        self._update_auxiliary_state(current, interaction)

        # 12. Update mood (with carryover)
        self._mood_engine.update_mood(
            user_id, new_vector.category, current.intensity,
        )
        current.mood = self._mood_engine.get_mood(user_id)
        current.mood_label = build_mood_label(current)

        # 13. Record relationship interaction
        self._relationship_engine.record_interaction(
            user_id,
            is_positive=interaction.is_positive_interaction,
            sentiment=interaction.sentiment,
            shared_experience=interaction.shared_experience_detected,
            inside_joke=interaction.inside_joke_detected,
            important_date=interaction.important_date_detected,
            vulnerability=interaction.vulnerability_detected,
        )

        # 14. Apply regulation (with conversation context)
        conv_ctx = interaction.conversation_context
        actions = self._regulator.evaluate(user_id, current, conv_ctx)
        if actions:
            current = self._regulator.apply_actions(current, actions)

        # 15. Record state for oscillation detection
        self._regulator.record_state(user_id, current)

        # 16. Apply energy dynamics
        self._state_manager.apply_energy_decay(user_id)
        self._state_manager.apply_engagement_decay(user_id)

        # 17. Record for evaluation
        self._evaluator.record_snapshot(user_id, current)

        # 18. Tag the memory of this interaction
        self._tag_interaction_memory(user_id, current, interaction)

        current.timestamp = time.time()

        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(
            "Emotion updated: user=%s emotion=%s intensity=%.2f (%.1fms)",
            user_id, current.current_emotion.value, current.intensity, elapsed,
        )

        return current

    def get_snapshot(self, user_id: str) -> EmotionSnapshot:
        """Get a synchronous snapshot of emotional state."""
        return self._state_manager.get_state(user_id)

    # ----------------------------------------------------------
    # Negation-aware sentiment processing
    # ----------------------------------------------------------

    def _process_negation(self, interaction: EmotionInteraction) -> NegationResult:
        """
        Process negation in the user's message.

        Detects negation words, intensifiers, and diminishers
        to adjust sentiment interpretation.
        """
        if not self._config.negation_detection_enabled:
            return NegationResult(
                original_text=interaction.user_message,
                has_negation=False,
                adjusted_sentiment=interaction.sentiment,
                sentiment_confidence=interaction.sentiment_confidence,
            )

        text = interaction.user_message.lower()
        words = text.split()

        # Detect negation
        negation_words_found = [w for w in words if w in _NEGATION_WORDS]
        has_negation = len(negation_words_found) > 0 or interaction.negation_detected

        # Detect intensifiers
        intensifiers_found = [w for w in words if w in _INTENSIFIERS]
        intensifier_mult = 1.0
        for inf in intensifiers_found:
            intensifier_mult *= _INTENSIFIERS[inf]

        # Detect diminishers
        diminishers_found = [w for w in words if w in _DIMINISHERS]
        diminisher_mult = 1.0
        for dim in diminishers_found:
            diminisher_mult *= _DIMINISHERS[dim]

        # Adjust sentiment
        adjusted_sentiment = interaction.sentiment
        negation_magnitude = 0.0

        if has_negation:
            # Flip sentiment
            sentiment_flip = {
                "very_positive": "very_negative",
                "positive": "negative",
                "neutral": "neutral",
                "negative": "positive",
                "very_negative": "very_positive",
            }
            adjusted_sentiment = sentiment_flip.get(
                interaction.sentiment, interaction.sentiment,
            )
            negation_magnitude = self._config.negation_weight

        # Apply intensifier/diminisher to confidence
        confidence = interaction.sentiment_confidence * intensifier_mult * diminisher_mult
        confidence = max(0.0, min(1.0, confidence))

        return NegationResult(
            original_text=interaction.user_message,
            has_negation=has_negation,
            negation_words=negation_words_found,
            intensifiers=intensifiers_found,
            diminishers=diminishers_found,
            adjusted_sentiment=adjusted_sentiment,
            sentiment_confidence=confidence,
            negation_magnitude=negation_magnitude,
        )

    # ----------------------------------------------------------
    # Memory influence
    # ----------------------------------------------------------

    def _apply_memory_influence(
        self,
        user_id: str,
        current: EmotionSnapshot,
        interaction: EmotionInteraction,
    ) -> EmotionVector:
        """Apply influence from retrieved memories on current emotion."""
        # Use pre-computed influences from the interaction
        if interaction.retrieved_memory_emotions:
            return self._emotion_memory.compute_emotion_bias_from_memories(
                interaction.retrieved_memory_emotions,
            )

        # Otherwise, compute from mood-congruent recall
        memory_ids = interaction.metadata.get("retrieved_memory_ids", [])
        if not memory_ids:
            return EmotionVector()

        influences = self._emotion_memory.compute_retrieval_bias(
            user_id, current.mood.mood_type, memory_ids,
        )
        return self._emotion_memory.compute_emotion_bias_from_memories(influences)

    # ----------------------------------------------------------
    # Interaction memory tagging
    # ----------------------------------------------------------

    def _tag_interaction_memory(
        self,
        user_id: str,
        state: EmotionSnapshot,
        interaction: EmotionInteraction,
    ) -> None:
        """Tag the memory of this interaction with emotional metadata."""
        memory_id = interaction.metadata.get("memory_id")
        if memory_id is None:
            return

        self._emotion_memory.tag_memory(
            memory_id=memory_id,
            user_id=user_id,
            emotion_state=state,
        )

    # ----------------------------------------------------------
    # Mood carryover
    # ----------------------------------------------------------

    def apply_mood_carryover(
        self,
        user_id: str,
        hours_since_last: float,
    ) -> EmotionSnapshot:
        """
        Apply mood carryover when resuming a conversation.

        Args:
            user_id: The user.
            hours_since_last: Hours since the last interaction.

        Returns:
            Updated emotional state with carryover applied.
        """
        state = self._state_manager.get_state(user_id)

        # Apply time-based mood decay
        self._mood_engine.apply_natural_decay(user_id)

        # Apply relationship time regression
        now = time.time()
        self._relationship_engine._apply_time_regression(
            self._relationship_engine.get_state(user_id), now,
        )

        # Update hours since contact
        state.hours_since_contact = hours_since_last
        state.timestamp = now

        # Apply abandonment stage
        from emotion.context import build_abandonment_stage
        state.abandonment_stage = build_abandonment_stage(state, hours_since_last)

        return state

    # ----------------------------------------------------------
    # State updater callback (for BrainOrchestrator)
    # ----------------------------------------------------------

    async def state_updater(
        self,
        user_id: str,
        mood_shift: float = 0.0,
        context: Any = None,
    ) -> None:
        """
        Callback for BrainOrchestrator post-response state update.

        This is called in step 9 of the pipeline with
        reflection.relationship_impact as mood_shift.
        """
        if mood_shift != 0.0:
            self._state_manager.update_valence(user_id, mood_shift * 0.1)

        # Apply energy recovery after each interaction
        self._state_manager.apply_energy_recovery(user_id)

    # ----------------------------------------------------------
    # Integration helpers
    # ----------------------------------------------------------

    def get_brain_emotional_state(self, user_id: str) -> Dict[str, Any]:
        """
        Get emotional state formatted for brain.interfaces.EmotionalState.

        This is the primary bridge method.
        """
        snapshot = self.get_snapshot(user_id)
        return build_brain_emotional_state(snapshot)

    def get_personality_context(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Get emotional context for the personality engine.

        Returns kwargs for build_personality_context().
        """
        snapshot = self.get_snapshot(user_id)
        return build_personality_emotion_context(snapshot)

    def get_emotion_metadata(self, user_id: str) -> Dict[str, Any]:
        """
        Get emotion metadata for BrainResponse.metadata.
        """
        snapshot = self.get_snapshot(user_id)
        return build_emotion_metadata(snapshot)

    def get_realism_metrics(self, user_id: str) -> Dict[str, Any]:
        """Get emotional realism metrics for a user."""
        rel_state = self._relationship_engine.get_state(user_id)
        metrics = self._evaluator.compute_metrics(user_id, rel_state)
        return metrics.to_dict()

    # ----------------------------------------------------------
    # Direct manipulation (for testing and special cases)
    # ----------------------------------------------------------

    def set_emotion_directly(
        self,
        user_id: str,
        *,
        valence: Optional[float] = None,
        arousal: Optional[float] = None,
        intensity: Optional[float] = None,
        mood_type: Optional[MoodType] = None,
    ) -> EmotionSnapshot:
        """Set emotional state directly (for testing or crisis)."""
        state = self._state_manager.get_state(user_id)
        if valence is not None:
            state.emotion_vector.valence = valence
        if arousal is not None:
            state.emotion_vector.arousal = arousal
        if intensity is not None:
            state.intensity = intensity
        state.current_emotion = state.emotion_vector.category
        if mood_type is not None:
            self._mood_engine.set_mood_directly(user_id, mood_type, 0.5)
            state.mood = self._mood_engine.get_mood(user_id)
        state.timestamp = time.time()
        return state

    # ----------------------------------------------------------
    # Serialization
    # ----------------------------------------------------------

    def to_dict(self, user_id: str) -> Dict[str, Any]:
        """Serialize complete emotion state for a user."""
        snapshot = self.get_snapshot(user_id)
        return {
            "snapshot": snapshot.to_dict(),
            "mood": self._mood_engine.to_dict(user_id),
            "relationship": self._relationship_engine.to_dict(user_id),
            "emotion_memory": self._emotion_memory.to_dict(user_id),
        }

    def from_dict(self, user_id: str, data: Dict[str, Any]) -> None:
        """Deserialize emotion state for a user."""
        if "snapshot" in data:
            snapshot = EmotionSnapshot.from_dict(data["snapshot"])
            self._state_manager._states[user_id] = snapshot
        if "mood" in data:
            self._mood_engine.from_dict(user_id, data["mood"])
        if "relationship" in data:
            self._relationship_engine.from_dict(user_id, data["relationship"])
        if "emotion_memory" in data:
            self._emotion_memory.from_dict(data["emotion_memory"])

    # ----------------------------------------------------------
    # Private helpers
    # ----------------------------------------------------------

    def _compute_interaction_deltas(
        self,
        current: EmotionSnapshot,
        interaction: EmotionInteraction,
        negation_result: Optional[NegationResult] = None,
    ) -> tuple:
        """
        Compute valence, arousal, and intensity deltas
        from an interaction, adjusted for negation.
        """
        valence_delta = 0.0
        arousal_delta = 0.0
        intensity_delta = 0.0

        # Use negation-adjusted sentiment
        sentiment = interaction.sentiment
        if negation_result is not None and negation_result.has_negation:
            sentiment = negation_result.adjusted_sentiment

        # Sentiment → valence
        sentiment_valence = {
            "very_positive": 0.2,
            "positive": 0.1,
            "neutral": 0.0,
            "negative": -0.1,
            "very_negative": -0.2,
        }
        valence_delta += sentiment_valence.get(sentiment, 0.0)

        # Intent → arousal
        intent_arousal = {
            "seek_comfort": -0.05,
            "emotional_vent": 0.15,
            "flirt": 0.1,
            "greet": 0.05,
            "farewell": -0.05,
            "ask_question": 0.05,
            "share_experience": 0.05,
            "command": 0.1,
            "casual_chat": 0.0,
            "test_boundary": 0.15,
        }
        arousal_delta += intent_arousal.get(interaction.intent, 0.0)

        # Emotional cues → valence and arousal
        cue_valence = {
            "sadness": -0.15,
            "joy": 0.15,
            "anger": -0.1,
            "fear": -0.1,
            "love": 0.2,
            "excitement": 0.15,
            "frustration": -0.1,
            "gratitude": 0.15,
            "vulnerability": -0.05,
        }
        for cue in interaction.emotional_cues:
            cue_lower = cue.lower()
            for key, delta in cue_valence.items():
                if key in cue_lower:
                    valence_delta += delta
                    arousal_delta += abs(delta) * 0.5

        # Conversation quality → stability
        if interaction.conversation_quality > 0.7:
            self._state_manager.update_stability(
                interaction.user_id, 0.02,
            )
        elif interaction.conversation_quality < 0.3:
            self._state_manager.update_stability(
                interaction.user_id, -0.02,
            )

        # Special detections
        if interaction.vulnerability_detected:
            valence_delta -= 0.05
            intensity_delta += 0.1

        if interaction.shared_experience_detected:
            valence_delta += 0.1
            intensity_delta += 0.05

        if interaction.inside_joke_detected:
            valence_delta += 0.15
            arousal_delta += 0.05

        # Conversation context influence
        if interaction.conversation_context is not None:
            ctx = interaction.conversation_context
            # High engagement → more responsive
            if ctx.user_engagement_level > 0.7:
                valence_delta *= 1.2
            # High reciprocity → more positive
            if ctx.reciprocity_level > 0.7:
                valence_delta += 0.03

        # Clamp deltas
        max_delta = self._config.max_intensity_delta
        valence_delta = max(-max_delta, min(max_delta, valence_delta))
        arousal_delta = max(-max_delta, min(max_delta, arousal_delta))
        intensity_delta = max(-max_delta, min(max_delta, intensity_delta))

        return valence_delta, arousal_delta, intensity_delta

    def _update_auxiliary_state(
        self,
        state: EmotionSnapshot,
        interaction: EmotionInteraction,
    ) -> None:
        """Update energy, engagement, and confidence from interaction."""
        user_id = interaction.user_id

        # Energy
        if interaction.is_positive_interaction:
            self._state_manager.update_energy(
                user_id,
                self._config.max_energy_from_interaction * interaction.conversation_quality,
            )
        else:
            self._state_manager.update_energy(
                user_id, -self._config.energy_drain_rate,
            )

        # Social engagement
        if interaction.intent in ("greet", "casual_chat", "share_experience"):
            self._state_manager.update_engagement(
                user_id, self._config.engagement_build_rate,
            )
        elif interaction.intent == "farewell":
            self._state_manager.update_engagement(
                user_id, -self._config.engagement_decay_rate * 2,
            )

        # Confidence
        if interaction.is_positive_interaction:
            self._state_manager.update_confidence(
                user_id, self._config.confidence_build_rate,
            )
        else:
            self._state_manager.update_confidence(
                user_id, -self._config.confidence_decay_rate,
            )

        # Update the snapshot from state manager
        updated = self._state_manager.get_state(user_id)
        state.energy_level = updated.energy_level
        state.social_engagement = updated.social_engagement
        state.confidence = updated.confidence
