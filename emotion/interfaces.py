"""
Affective Intelligence Engine — Interfaces and Data Types.

Defines all data structures, enums, configuration, and protocols
for the emotion subsystem. These types are the contract between
the emotion engine and the rest of Nyra's architecture.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


# ============================================================
# Enums
# ============================================================


class EmotionCategory(Enum):
    """Primary emotion categories (Plutchik-inspired)."""
    JOY = "joy"
    TRUST = "trust"
    FEAR = "fear"
    SURPRISE = "surprise"
    SADNESS = "sadness"
    DISGUST = "disgust"
    ANGER = "anger"
    ANTICIPATION = "anticipation"
    NEUTRAL = "neutral"


class MoodType(Enum):
    """Persistent background mood types."""
    CONTENT = "content"
    MELANCHOLY = "melancholy"
    ENERGETIC = "energetic"
    CALM = "calm"
    ANXIOUS = "anxious"
    IRRITABLE = "irritable"
    EUPHORIC = "euphoric"
    REFLECTIVE = "reflective"
    NEUTRAL = "neutral"


class RegulationStrategy(Enum):
    """How the engine regulates emotional responses."""
    NONE = "none"
    DAMPEN = "dampen"
    AMPLIFY = "amplify"
    STABILIZE = "stabilize"
    REDIRECT = "redirect"
    RECOVER = "recover"
    ADAPTIVE = "adaptive"


class AdaptationMode(Enum):
    """How regulation adapts over time."""
    CONSERVATIVE = "conservative"  # Minimal intervention
    BALANCED = "balanced"          # Standard intervention
    AGGRESSIVE = "aggressive"      # Strong intervention
    RECOVERY_FOCUSED = "recovery_focused"  # Focus on recovery


class TransitionType(Enum):
    """Types of emotional transitions."""
    GRADUAL = "gradual"
    ABRUPT = "abrupt"
    OSCILLATING = "oscillating"
    DECAY = "decay"
    SPIKE = "spike"


class RelationshipPhase(Enum):
    """Phases of emotional relationship influence."""
    STRANGER = "stranger"
    ACQUAINTANCE = "acquaintance"
    FAMILIAR = "familiar"
    CLOSE = "close"
    INTIMATE = "intimate"
    DEEP_BOND = "deep_bond"


# ============================================================
# Core data classes
# ============================================================


@dataclass
class AffectiveConfig:
    """
    Configuration for the affective engine.

    All parameters are tunable. No hardcoded assumptions about
    attachment style or emotional model.
    """
    # Transition parameters
    transition_speed: float = 0.3          # 0.0=instant, 1.0=very slow
    transition_smoothing: float = 0.7      # EMA smoothing factor
    max_intensity_delta: float = 0.4       # Max change per update cycle

    # Regulation parameters
    oscillation_window: int = 5            # Turns to check for oscillation
    oscillation_threshold: float = 0.6     # Delta threshold for oscillation
    recovery_rate: float = 0.1             # How fast to recover to baseline
    stability_floor: float = 0.2           # Minimum emotional stability

    # Mood parameters
    mood_decay_rate: float = 0.02          # How fast mood decays per turn
    mood_influence_weight: float = 0.3     # How much mood affects state
    mood_recovery_speed: float = 0.05      # Speed of mood recovery to neutral

    # Energy parameters
    energy_recovery_rate: float = 0.05     # Energy recovery per turn
    energy_drain_rate: float = 0.1         # Energy drain from intensity
    max_energy_from_interaction: float = 0.2

    # Social engagement parameters
    engagement_build_rate: float = 0.1     # How fast engagement builds
    engagement_decay_rate: float = 0.05    # How fast engagement decays

    # Relationship influence
    trust_build_rate: float = 0.02         # Per positive interaction
    trust_decay_rate: float = 0.01         # Per negative interaction
    comfort_build_rate: float = 0.015      # Per comfortable interaction
    familiarity_build_rate: float = 0.01   # Per conversation turn

    # Confidence parameters
    confidence_build_rate: float = 0.02    # Per successful interaction
    confidence_decay_rate: float = 0.03    # Per failed interaction
    confidence_baseline: float = 0.5       # Starting confidence

    # Relationship regression parameters
    trust_time_decay_rate: float = 0.005   # Trust decay per hour without interaction
    comfort_time_decay_rate: float = 0.003 # Comfort decay per hour
    familiarity_time_decay_rate: float = 0.001  # Familiarity decay per hour
    regression_floor: float = 0.05         # Minimum trust/comfort before stop decaying

    # Attachment repair parameters
    repair_threshold: float = 0.3          # Trust level below which repair is needed
    repair_boost_rate: float = 0.04        # Trust repair per positive interaction
    repair_momentum_bonus: float = 0.02    # Bonus for consecutive positive interactions
    repair_max_streak: int = 10            # Max streak for momentum bonus

    # Emotion-memory interaction parameters
    emotion_memory_weight: float = 0.15    # How much emotions bias memory retrieval
    memory_emotion_weight: float = 0.1     # How much retrieved memories influence emotion
    emotional_memory_decay: float = 0.02   # How fast emotional charge on memories fades

    # Negation-aware sentiment parameters
    negation_detection_enabled: bool = True
    negation_weight: float = 0.8           # How much negation flips sentiment
    intensifier_weight: float = 1.3        # How much intensifiers amplify sentiment
    diminisher_weight: float = 0.5         # How much diminishers reduce sentiment

    # Adaptive regulation parameters
    adaptation_window: int = 10            # Interactions to evaluate for adaptation
    adaptation_sensitivity: float = 0.1    # How fast regulation adapts
    baseline_valence: float = 0.1          # Neutral valence baseline
    baseline_arousal: float = 0.2          # Neutral arousal baseline

    # Bounds
    min_valence: float = -1.0
    max_valence: float = 1.0
    min_arousal: float = 0.0
    max_arousal: float = 1.0
    min_intensity: float = 0.0
    max_intensity: float = 1.0


@dataclass
class EmotionVector:
    """
    Multi-dimensional emotion representation.

    Uses a continuous vector space rather than discrete categories
    for smooth transitions and nuanced emotional states.
    """
    valence: float = 0.0       # -1.0 (negative) to 1.0 (positive)
    arousal: float = 0.0       # 0.0 (calm) to 1.0 (activated)
    dominance: float = 0.5     # 0.0 (submissive) to 1.0 (dominant)

    @property
    def category(self) -> EmotionCategory:
        """Map vector to nearest emotion category."""
        if self.valence > 0.3 and self.arousal > 0.5:
            return EmotionCategory.JOY
        if self.valence > 0.3 and self.arousal <= 0.5:
            return EmotionCategory.TRUST
        if self.valence < -0.3 and self.arousal > 0.6:
            return EmotionCategory.ANGER
        if self.valence < -0.3 and self.arousal <= 0.4:
            return EmotionCategory.SADNESS
        if self.valence < -0.1 and self.arousal > 0.5:
            return EmotionCategory.FEAR
        if abs(self.valence) < 0.1 and self.arousal > 0.7:
            return EmotionCategory.SURPRISE
        if self.valence < -0.2 and self.arousal < 0.3:
            return EmotionCategory.DISGUST
        if self.valence > 0.1 and self.arousal > 0.3:
            return EmotionCategory.ANTICIPATION
        return EmotionCategory.NEUTRAL

    def magnitude(self) -> float:
        """Overall emotional intensity magnitude."""
        return (self.valence ** 2 + self.arousal ** 2 + (self.dominance - 0.5) ** 2) ** 0.5

    def distance_to(self, other: "EmotionVector") -> float:
        """Euclidean distance between two emotion vectors."""
        return (
            (self.valence - other.valence) ** 2
            + (self.arousal - other.arousal) ** 2
            + (self.dominance - other.dominance) ** 2
        ) ** 0.5

    def to_dict(self) -> Dict[str, float]:
        return {
            "valence": self.valence,
            "arousal": self.arousal,
            "dominance": self.dominance,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> "EmotionVector":
        return cls(
            valence=float(data.get("valence", 0.0)),
            arousal=float(data.get("arousal", 0.0)),
            dominance=float(data.get("dominance", 0.5)),
        )


@dataclass
class MoodState:
    """
    Persistent background mood.

    Mood evolves slowly over time and influences the emotional
    baseline. Unlike emotions, moods persist across conversations.
    """
    mood_type: MoodType = MoodType.NEUTRAL
    intensity: float = 0.3                # 0.0-1.0
    stability: float = 0.7                # 0.0-1.0 (how stable the mood is)
    created_at: float = 0.0               # Timestamp
    last_influenced: float = 0.0          # Last interaction timestamp
    influence_count: int = 0              # How many interactions influenced this mood
    decay_accumulator: float = 0.0        # Accumulated decay

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mood_type": self.mood_type.value,
            "intensity": self.intensity,
            "stability": self.stability,
            "created_at": self.created_at,
            "last_influenced": self.last_influenced,
            "influence_count": self.influence_count,
            "decay_accumulator": self.decay_accumulator,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MoodState":
        return cls(
            mood_type=MoodType(data.get("mood_type", "neutral")),
            intensity=float(data.get("intensity", 0.3)),
            stability=float(data.get("stability", 0.7)),
            created_at=float(data.get("created_at", 0.0)),
            last_influenced=float(data.get("last_influenced", 0.0)),
            influence_count=int(data.get("influence_count", 0)),
            decay_accumulator=float(data.get("decay_accumulator", 0.0)),
        )


@dataclass
class EmotionSnapshot:
    """
    Complete snapshot of the emotional state at a point in time.

    This is what the engine exposes to other systems.
    """
    emotion_vector: EmotionVector = field(default_factory=EmotionVector)
    current_emotion: EmotionCategory = EmotionCategory.NEUTRAL
    mood: MoodState = field(default_factory=MoodState)
    intensity: float = 0.3
    stability: float = 0.7
    energy_level: float = 0.5
    social_engagement: float = 0.3
    confidence: float = 0.5
    timestamp: float = 0.0
    user_id: str = ""

    # Compatibility fields (maps to brain.interfaces.EmotionalState)
    mood_label: str = "comfortable_quiet"
    sexual_tension: float = 0.0
    bleed_active: Optional[str] = None
    bleed_intensity: float = 0.0
    abandonment_stage: str = "normal"
    cycle_phase: Optional[str] = None
    hours_since_contact: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "emotion_vector": self.emotion_vector.to_dict(),
            "current_emotion": self.current_emotion.value,
            "mood": self.mood.to_dict(),
            "intensity": self.intensity,
            "stability": self.stability,
            "energy_level": self.energy_level,
            "social_engagement": self.social_engagement,
            "confidence": self.confidence,
            "timestamp": self.timestamp,
            "user_id": self.user_id,
            "mood_label": self.mood_label,
            "sexual_tension": self.sexual_tension,
            "bleed_active": self.bleed_active,
            "bleed_intensity": self.bleed_intensity,
            "abandonment_stage": self.abandonment_stage,
            "cycle_phase": self.cycle_phase,
            "hours_since_contact": self.hours_since_contact,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EmotionSnapshot":
        ev_data = data.get("emotion_vector", {})
        mood_data = data.get("mood", {})
        return cls(
            emotion_vector=EmotionVector.from_dict(ev_data),
            current_emotion=EmotionCategory(data.get("current_emotion", "neutral")),
            mood=MoodState.from_dict(mood_data),
            intensity=float(data.get("intensity", 0.3)),
            stability=float(data.get("stability", 0.7)),
            energy_level=float(data.get("energy_level", 0.5)),
            social_engagement=float(data.get("social_engagement", 0.3)),
            confidence=float(data.get("confidence", 0.5)),
            timestamp=float(data.get("timestamp", 0.0)),
            user_id=data.get("user_id", ""),
            mood_label=data.get("mood_label", "comfortable_quiet"),
            sexual_tension=float(data.get("sexual_tension", 0.0)),
            bleed_active=data.get("bleed_active"),
            bleed_intensity=float(data.get("bleed_intensity", 0.0)),
            abandonment_stage=data.get("abandonment_stage", "normal"),
            cycle_phase=data.get("cycle_phase"),
            hours_since_contact=float(data.get("hours_since_contact", 0.0)),
        )


@dataclass
class TransitionRule:
    """Configurable rule for emotional transitions."""
    source: EmotionCategory
    target: EmotionCategory
    transition_type: TransitionType = TransitionType.GRADUAL
    speed: float = 0.3                      # 0.0=instant, 1.0=very slow
    max_delta: float = 0.5                  # Max change per step
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source.value,
            "target": self.target.value,
            "transition_type": self.transition_type.value,
            "speed": self.speed,
            "max_delta": self.max_delta,
            "enabled": self.enabled,
        }


@dataclass
class RegulationAction:
    """An action taken by the regulation system."""
    strategy: RegulationStrategy
    reason: str
    magnitude: float = 0.0
    target_valence: Optional[float] = None
    target_arousal: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy.value,
            "reason": self.reason,
            "magnitude": self.magnitude,
            "target_valence": self.target_valence,
            "target_arousal": self.target_arousal,
        }


@dataclass
class RelationshipEmotionState:
    """Tracks how the relationship influences emotions."""
    trust_level: float = 0.3               # 0.0-1.0
    comfort_level: float = 0.2             # 0.0-1.0
    familiarity_level: float = 0.1         # 0.0-1.0
    shared_experiences: int = 0
    conversation_count: int = 0
    last_interaction_timestamp: float = 0.0
    phase: RelationshipPhase = RelationshipPhase.STRANGER
    positive_interactions: int = 0
    negative_interactions: int = 0
    consecutive_positive_streak: int = 0   # For attachment repair momentum
    needs_repair: bool = False             # Whether trust needs repair
    repair_progress: float = 0.0           # 0.0-1.0 repair progress

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trust_level": self.trust_level,
            "comfort_level": self.comfort_level,
            "familiarity_level": self.familiarity_level,
            "shared_experiences": self.shared_experiences,
            "conversation_count": self.conversation_count,
            "last_interaction_timestamp": self.last_interaction_timestamp,
            "phase": self.phase.value,
            "positive_interactions": self.positive_interactions,
            "negative_interactions": self.negative_interactions,
            "consecutive_positive_streak": self.consecutive_positive_streak,
            "needs_repair": self.needs_repair,
            "repair_progress": self.repair_progress,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RelationshipEmotionState":
        return cls(
            trust_level=float(data.get("trust_level", 0.3)),
            comfort_level=float(data.get("comfort_level", 0.2)),
            familiarity_level=float(data.get("familiarity_level", 0.1)),
            shared_experiences=int(data.get("shared_experiences", 0)),
            conversation_count=int(data.get("conversation_count", 0)),
            last_interaction_timestamp=float(data.get("last_interaction_timestamp", 0.0)),
            phase=RelationshipPhase(data.get("phase", "stranger")),
            positive_interactions=int(data.get("positive_interactions", 0)),
            negative_interactions=int(data.get("negative_interactions", 0)),
            consecutive_positive_streak=int(data.get("consecutive_positive_streak", 0)),
            needs_repair=bool(data.get("needs_repair", False)),
            repair_progress=float(data.get("repair_progress", 0.0)),
        )


# ============================================================
# Emotion-Memory Interaction Types
# ============================================================


@dataclass
class EmotionalMemoryTag:
    """Emotional charge attached to a memory."""
    memory_id: str = ""
    valence_at_encoding: float = 0.0      # Emotional valence when memory was formed
    arousal_at_encoding: float = 0.0      # Emotional arousal when formed
    emotional_significance: float = 0.0   # 0.0-1.0 how emotionally significant
    mood_at_encoding: str = "neutral"     # Mood when memory was formed
    emotional_tags: List[str] = field(default_factory=list)  # e.g., ["joy", "nostalgia"]
    created_at: float = 0.0
    last_accessed: float = 0.0
    access_count: int = 0
    decay_rate: float = 0.02             # How fast emotional charge fades

    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory_id": self.memory_id,
            "valence_at_encoding": self.valence_at_encoding,
            "arousal_at_encoding": self.arousal_at_encoding,
            "emotional_significance": self.emotional_significance,
            "mood_at_encoding": self.mood_at_encoding,
            "emotional_tags": self.emotional_tags,
            "created_at": self.created_at,
            "last_accessed": self.last_accessed,
            "access_count": self.access_count,
            "decay_rate": self.decay_rate,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EmotionalMemoryTag":
        return cls(
            memory_id=data.get("memory_id", ""),
            valence_at_encoding=float(data.get("valence_at_encoding", 0.0)),
            arousal_at_encoding=float(data.get("arousal_at_encoding", 0.0)),
            emotional_significance=float(data.get("emotional_significance", 0.0)),
            mood_at_encoding=data.get("mood_at_encoding", "neutral"),
            emotional_tags=data.get("emotional_tags", []),
            created_at=float(data.get("created_at", 0.0)),
            last_accessed=float(data.get("last_accessed", 0.0)),
            access_count=int(data.get("access_count", 0)),
            decay_rate=float(data.get("decay_rate", 0.02)),
        )


@dataclass
class EmotionalMemoryInfluence:
    """The influence of retrieved memories on current emotion."""
    memory_id: str = ""
    valence_shift: float = 0.0           # How much this memory shifts valence
    arousal_shift: float = 0.0           # How much this memory shifts arousal
    emotional_tags: List[str] = field(default_factory=list)
    confidence: float = 0.0              # How confident we are in this influence
    source: str = "retrieval"            # How this influence was triggered


@dataclass
class NegationResult:
    """Result of negation-aware sentiment analysis."""
    original_text: str = ""
    has_negation: bool = False
    negation_words: List[str] = field(default_factory=list)
    intensifiers: List[str] = field(default_factory=list)
    diminishers: List[str] = field(default_factory=list)
    adjusted_sentiment: str = "neutral"
    sentiment_confidence: float = 0.5
    negation_magnitude: float = 0.0      # How much negation flipped sentiment
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConversationContext:
    """Context about the conversation that influences emotions."""
    turn_count: int = 0
    conversation_duration: float = 0.0   # Seconds
    topic_sentiment_trajectory: List[float] = field(default_factory=list)
    emotional_arc: List[str] = field(default_factory=list)  # e.g., ["positive", "negative", "recovering"]
    user_engagement_level: float = 0.5   # 0.0-1.0
    reciprocity_level: float = 0.5       # 0.0-1.0 (how much user reciprocates)
    vulnerability_expressed: bool = False
    positive_moments: int = 0
    negative_moments: int = 0
    repair_opportunities: int = 0        # Times trust could be repaired

    def to_dict(self) -> Dict[str, Any]:
        return {
            "turn_count": self.turn_count,
            "conversation_duration": self.conversation_duration,
            "topic_sentiment_trajectory": self.topic_sentiment_trajectory,
            "emotional_arc": self.emotional_arc,
            "user_engagement_level": self.user_engagement_level,
            "reciprocity_level": self.reciprocity_level,
            "vulnerability_expressed": self.vulnerability_expressed,
            "positive_moments": self.positive_moments,
            "negative_moments": self.negative_moments,
            "repair_opportunities": self.repair_opportunities,
        }


@dataclass
class EmotionalRealismMetrics:
    """Metrics for evaluating emotional realism."""
    consistency_score: float = 0.0       # 0.0-1.0 emotional consistency
    transition_smoothness: float = 0.0   # 0.0-1.0 how smooth transitions are
    recovery_rate: float = 0.0           # How fast emotions recover from extremes
    relationship_coherence: float = 0.0  # How well relationship tracks
    mood_stability: float = 0.0          # How stable mood is
    emotional_range: float = 0.0         # 0.0-1.0 range of emotions expressed
    response_appropriateness: float = 0.0  # 0.0-1.0 how appropriate responses are
    memory_integration: float = 0.0      # 0.0-1.0 how well memories influence emotion
    overall_score: float = 0.0           # 0.0-1.0 weighted average
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "consistency_score": self.consistency_score,
            "transition_smoothness": self.transition_smoothness,
            "recovery_rate": self.recovery_rate,
            "relationship_coherence": self.relationship_coherence,
            "mood_stability": self.mood_stability,
            "emotional_range": self.emotional_range,
            "response_appropriateness": self.response_appropriateness,
            "memory_integration": self.memory_integration,
            "overall_score": self.overall_score,
            "details": self.details,
        }


# ============================================================
# Protocols
# ============================================================


@runtime_checkable
class EmotionEngineProtocol(Protocol):
    """Protocol defining what the emotion engine must implement."""

    async def get_state(self, user_id: str) -> EmotionSnapshot:
        """Get the current emotional state for a user."""
        ...

    async def update_state(
        self,
        user_id: str,
        interaction: "EmotionInteraction",
    ) -> EmotionSnapshot:
        """Update emotional state based on an interaction."""
        ...

    def get_snapshot(self, user_id: str) -> EmotionSnapshot:
        """Get a synchronous snapshot of emotional state."""
        ...


@dataclass
class EmotionInteraction:
    """
    Represents an interaction that influences emotional state.

    Used by the engine to process emotional changes.
    """
    user_message: str = ""
    user_id: str = ""
    sentiment: str = "neutral"
    sentiment_confidence: float = 0.5
    intent: str = "casual_chat"
    emotional_cues: List[str] = field(default_factory=list)
    conversation_quality: float = 0.5      # 0.0-1.0
    is_positive_interaction: bool = True
    shared_experience_detected: bool = False
    inside_joke_detected: bool = False
    important_date_detected: bool = False
    vulnerability_detected: bool = False
    negation_detected: bool = False        # Negation in user message
    conversation_context: Optional[ConversationContext] = None
    retrieved_memory_emotions: List[EmotionalMemoryInfluence] = field(default_factory=list)
    timestamp: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
