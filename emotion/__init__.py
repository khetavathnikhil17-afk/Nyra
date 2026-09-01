"""
Affective Intelligence Engine for Nyra.

Provides emotional state management, mood tracking, smooth
transitions, regulation, and relationship influence.

Enhanced with:
  - Negation-aware sentiment processing
  - Mood carryover across conversations
  - Emotion-memory interaction
  - Conversation context influence
  - Adaptive regulation
  - Emotional realism evaluation
  - Attachment repair and trust decay

Usage:
    from emotion import EmotionEngine, EmotionInteraction

    engine = EmotionEngine()
    await engine.initialize()

    # Get emotional state (compatible with ContextEngine)
    state = await engine.get_state("user1")

    # Update from interaction
    interaction = EmotionInteraction(
        user_message="I love this!",
        user_id="user1",
        sentiment="positive",
        intent="share_experience",
        is_positive_interaction=True,
    )
    updated = await engine.update_state("user1", interaction)

    # Get brain-compatible state
    brain_state = engine.get_brain_emotional_state("user1")

    # Use as state_updater for BrainOrchestrator
    await engine.state_updater("user1", mood_shift=0.1)

    # Get emotional realism metrics
    metrics = engine.get_realism_metrics("user1")
"""

from emotion.engine import EmotionEngine
from emotion.emotion_memory import EmotionMemorySystem
from emotion.evaluation import EmotionalRealismEvaluator
from emotion.interfaces import (
    AdaptationMode,
    AffectiveConfig,
    ConversationContext,
    EmotionCategory,
    EmotionalMemoryInfluence,
    EmotionalMemoryTag,
    EmotionalRealismMetrics,
    EmotionInteraction,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
    MoodType,
    NegationResult,
    RelationshipEmotionState,
    RelationshipPhase,
    RegulationAction,
    RegulationStrategy,
    TransitionRule,
    TransitionType,
)

__all__ = [
    # Core
    "EmotionEngine",
    "EmotionMemorySystem",
    "EmotionalRealismEvaluator",
    "EmotionSnapshot",
    "EmotionVector",
    "EmotionInteraction",
    # Config
    "AffectiveConfig",
    # Enums
    "AdaptationMode",
    "EmotionCategory",
    "MoodType",
    "RegulationStrategy",
    "TransitionType",
    "RelationshipPhase",
    # States
    "MoodState",
    "RelationshipEmotionState",
    "RegulationAction",
    "TransitionRule",
    # Emotion-Memory
    "EmotionalMemoryTag",
    "EmotionalMemoryInfluence",
    # Conversation
    "ConversationContext",
    "NegationResult",
    # Evaluation
    "EmotionalRealismMetrics",
]
