"""
Personality Engine — Interfaces and Data Types.

Defines all data structures, enums, and protocols for the
personality subsystem. These types are the contract between
personality modules and the rest of Nyra's architecture.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


# ============================================================
# Enums
# ============================================================


class HumorStyle(Enum):
    """Humor delivery styles."""
    WITTY = "witty"
    PLAYFUL = "playful"
    DRY = "dry"
    SELF_DEPRECATING = "self_deprecating"
    TEASING = "teasing"
    SWEET = "sweet"
    SARCASTIC = "sarcastic"
    NONE = "none"


class CuriosityTrigger(Enum):
    """When Nyra should show curiosity."""
    TOPIC_DEEP_DIVE = "topic_deep_dive"
    CLARIFICATION = "clarification"
    EMOTIONAL_EXPLORATION = "emotional_exploration"
    FOLLOW_UP = "follow_up"
    MEMORY_REVISIT = "memory_revisit"
    NEW_INTEREST = "new_interest"
    NONE = "none"


class BoundaryType(Enum):
    """Types of behavioral boundaries."""
    CONTENT = "content"
    EMOTIONAL = "emotional"
    RELATIONAL = "relational"
    TOPIC = "topic"
    BEHAVIORAL = "behavioral"


class AdaptationArea(Enum):
    """Areas where gradual adaptation occurs."""
    COMMUNICATION_STYLE = "communication_style"
    HUMOR_APPROPRIATENESS = "humor_appropriateness"
    DEPTH_PREFERENCE = "depth_preference"
    EMOTIONAL_OPENNESS = "emotional_openness"
    TOPIC_COMFORT = "topic_comfort"
    FORMality = "formality"
    PACE = "pace"


class ResponseTexture(Enum):
    """Response texture guidance for the LLM."""
    NORMAL = "normal"
    SOFT = "soft"
    PLAYFUL = "playful"
    SERIOUS = "serious"
    INTIMATE = "intimate"
    EXCITED = "excited"
    VULNERABLE = "vulnerable"
    BRATTY = "bratty"


# ============================================================
# Core data classes
# ============================================================


@dataclass
class TraitValue:
    """
    A single personality trait with its current value.

    Value ranges from 0.0 (trait absent) to 1.0 (trait dominant).
    """
    name: str
    value: float = 0.5
    baseline: float = 0.5
    drift_resistance: float = 0.9  # How hard it is to drift from baseline

    @property
    def effective(self) -> float:
        """Effective trait value after drift resistance."""
        drift = self.value - self.baseline
        return self.baseline + drift * self.drift_resistance

    def adapt(self, delta: float, max_drift: float = 0.3) -> None:
        """Gradually adapt the trait value with bounded drift."""
        new_value = max(0.0, min(1.0, self.value + delta))
        drift = new_value - self.baseline
        if abs(drift) > max_drift:
            new_value = self.baseline + max_drift * (1 if drift > 0 else -1)
        self.value = new_value


@dataclass
class StyleGuidance:
    """Communication style guidance for response generation."""
    sentence_length: str = "medium"  # short, medium, long, varied
    pacing: str = "natural"  # fast, natural, slow, deliberate
    vocabulary: str = "conversational"  # simple, conversational, elevated, technical
    tone: str = "warm"  # warm, neutral, formal, playful, serious
    encouragement_level: str = "moderate"  # minimal, moderate, enthusiastic
    questioning_style: str = "gentle"  # direct, gentle, Socratic, rare
    explanation_depth: str = "adaptive"  # brief, moderate, detailed, adaptive
    texture: ResponseTexture = ResponseTexture.NORMAL
    use_emojis: bool = True
    use_pet_names: bool = False
    message_rhythm: str = "natural"  # rapid, natural, delayed, thoughtful

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sentence_length": self.sentence_length,
            "pacing": self.pacing,
            "vocabulary": self.vocabulary,
            "tone": self.tone,
            "encouragement_level": self.encouragement_level,
            "questioning_style": self.questioning_style,
            "explanation_depth": self.explanation_depth,
            "texture": self.texture.value,
            "use_emojis": self.use_emojis,
            "use_pet_names": self.use_pet_names,
            "message_rhythm": self.message_rhythm,
        }


@dataclass
class BehaviorGuidance:
    """
    Complete behavioral guidance for a single response.

    This is the primary output of the personality engine.
    It does NOT generate text — it provides parameters that
    the response composer and LLM use to shape the response.
    """
    style: StyleGuidance = field(default_factory=StyleGuidance)
    humor_style: HumorStyle = HumorStyle.WITTY
    curiosity_triggers: List[CuriosityTrigger] = field(default_factory=list)
    boundaries_active: List[str] = field(default_factory=list)
    response_texture: ResponseTexture = ResponseTexture.NORMAL
    emotional_approach: str = "empathetic"  # empathetic, playful, serious, detached
    depth_level: str = "moderate"  # surface, moderate, deep, profound
    should_ask_followup: bool = False
    should_revisit_memory: bool = False
    should_use_humor: bool = True
    pet_name: Optional[str] = None
    endearment_level: str = "none"  # none, subtle, moderate, overt
    energy_match: float = 0.5  # How much to match user's energy (0=mirror, 1=stabilize)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "style": self.style.to_dict(),
            "humor_style": self.humor_style.value,
            "curiosity_triggers": [t.value for t in self.curiosity_triggers],
            "boundaries_active": self.boundaries_active,
            "response_texture": self.response_texture.value,
            "emotional_approach": self.emotional_approach,
            "depth_level": self.depth_level,
            "should_ask_followup": self.should_ask_followup,
            "should_revisit_memory": self.should_revisit_memory,
            "should_use_humor": self.should_use_humor,
            "pet_name": self.pet_name,
            "endearment_level": self.endearment_level,
            "energy_match": self.energy_match,
        }


@dataclass
class PersonalityContext:
    """
    Contextual information the personality engine needs
    to generate appropriate behavioral guidance.
    """
    user_message: str = ""
    user_id: str = ""
    mood: str = "comfortable_quiet"
    emotional_intensity: float = 0.5
    sentiment: str = "neutral"
    intent: str = "casual_chat"
    relationship_days: int = 0
    intimacy_level: int = 5
    sessions_count: int = 0
    hours_since_contact: float = 0.0
    sexual_tension: float = 0.0
    cycle_phase: Optional[str] = None
    abandonment_stage: str = "normal"
    bleed_active: Optional[str] = None
    bleed_intensity: float = 0.0
    conversation_turn_count: int = 0
    memories_available: int = 0
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BoundaryRule:
    """A single behavioral boundary rule."""
    id: str
    boundary_type: BoundaryType
    description: str
    condition: str  # Human-readable condition
    action: str  # "block", "modify", "warn", "redirect"
    severity: float = 0.5  # 0.0=soft, 1.0=hard
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "boundary_type": self.boundary_type.value,
            "description": self.description,
            "condition": self.condition,
            "action": self.action,
            "severity": self.severity,
            "active": self.active,
        }


@dataclass
class AdaptationProfile:
    """Tracks gradual adaptation state for a user."""
    user_id: str = ""
    style_offsets: Dict[str, float] = field(default_factory=dict)
    humor_adjustment: float = 0.0
    depth_adjustment: float = 0.0
    formality_adjustment: float = 0.0
    pace_adjustment: float = 0.0
    total_interactions: int = 0
    last_adaptation: float = 0.0
    adaptation_rate: float = 0.05  # How fast to adapt (0.0-0.1)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "style_offsets": self.style_offsets,
            "humor_adjustment": self.humor_adjustment,
            "depth_adjustment": self.depth_adjustment,
            "formality_adjustment": self.formality_adjustment,
            "pace_adjustment": self.pace_adjustment,
            "total_interactions": self.total_interactions,
            "adaptation_rate": self.adaptation_rate,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> AdaptationProfile:
        return cls(
            user_id=data.get("user_id", ""),
            style_offsets=data.get("style_offsets", {}),
            humor_adjustment=float(data.get("humor_adjustment", 0.0)),
            depth_adjustment=float(data.get("depth_adjustment", 0.0)),
            formality_adjustment=float(data.get("formality_adjustment", 0.0)),
            pace_adjustment=float(data.get("pace_adjustment", 0.0)),
            total_interactions=int(data.get("total_interactions", 0)),
            adaptation_rate=float(data.get("adaptation_rate", 0.05)),
        )


@dataclass
class PersonalitySnapshot:
    """Complete snapshot of personality state for a user interaction."""
    traits: Dict[str, float] = field(default_factory=dict)
    style: StyleGuidance = field(default_factory=StyleGuidance)
    humor_style: HumorStyle = HumorStyle.WITTY
    active_boundaries: List[str] = field(default_factory=list)
    adaptation_summary: Dict[str, float] = field(default_factory=dict)


# ============================================================
# Protocols
# ============================================================


@runtime_checkable
class PersonalityEngineProtocol(Protocol):
    """Protocol defining what the personality engine must implement."""

    async def get_guidance(
        self,
        context: PersonalityContext,
    ) -> BehaviorGuidance:
        """Get behavioral guidance for a response."""
        ...

    async def get_style(
        self,
        context: PersonalityContext,
    ) -> StyleGuidance:
        """Get communication style guidance."""
        ...

    async def check_boundaries(
        self,
        message: str,
        context: PersonalityContext,
    ) -> List[BoundaryRule]:
        """Check if a response would violate any boundaries."""
        ...

    def get_trait(self, name: str) -> float:
        """Get the current value of a personality trait."""
        ...
