"""
Personality Engine — Central Coordinator.

The PersonalityEngine coordinates all personality subsystems
and provides the interface the Brain Orchestrator and
Response Composer expect.

It does NOT generate responses — it provides behavioral
guidance that shapes how the LLM constructs its response.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from personality.adaptation import AdaptationEngine
from personality.behavior import BehaviorEngine
from personality.boundaries import BoundaryEngine
from personality.curiosity import CuriosityEngine
from personality.humor import HumorEngine
from personality.interfaces import (
    BehaviorGuidance,
    BoundaryRule,
    CuriosityTrigger,
    HumorStyle,
    PersonalityContext,
    PersonalitySnapshot,
    StyleGuidance,
)
from personality.style import StyleEngine
from personality.traits import TraitManager

logger = logging.getLogger("nyra.personality.engine")


class PersonalityEngine:
    """
    Central personality coordinator for Nyra.

    Provides the interface the Brain Orchestrator expects:
        - get_guidance(context) → BehaviorGuidance
        - get_style(context) → StyleGuidance
        - check_boundaries(message, context) → List[BoundaryRule]
        - get_trait(name) → float

    Internally coordinates:
        - TraitManager: personality traits
        - StyleEngine: communication style
        - BehaviorEngine: behavioral guidance
        - AdaptationEngine: gradual adaptation
        - BoundaryEngine: behavioral boundaries
        - CuriosityEngine: curiosity triggers
        - HumorEngine: humor delivery
    """

    def __init__(
        self,
        *,
        traits: Optional[TraitManager] = None,
        style_engine: Optional[StyleEngine] = None,
        behavior_engine: Optional[BehaviorEngine] = None,
        adaptation_engine: Optional[AdaptationEngine] = None,
        boundary_engine: Optional[BoundaryEngine] = None,
        curiosity_engine: Optional[CuriosityEngine] = None,
        humor_engine: Optional[HumorEngine] = None,
    ) -> None:
        self._traits = traits or TraitManager()
        self._style = style_engine or StyleEngine()
        self._behavior = behavior_engine or BehaviorEngine()
        self._adaptation = adaptation_engine or AdaptationEngine()
        self._boundaries = boundary_engine or BoundaryEngine()
        self._curiosity = curiosity_engine or CuriosityEngine()
        self._humor = humor_engine or HumorEngine()
        self._ready = False

    @property
    def is_ready(self) -> bool:
        return self._ready

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def initialize(self) -> None:
        """Initialize the personality engine."""
        self._ready = True
        logger.info("PersonalityEngine initialized")

    async def shutdown(self) -> None:
        """Shut down the personality engine."""
        self._ready = False
        logger.info("PersonalityEngine shut down")

    # ----------------------------------------------------------
    # Core interface
    # ----------------------------------------------------------

    async def get_guidance(
        self,
        context: PersonalityContext,
    ) -> BehaviorGuidance:
        """
        Get complete behavioral guidance for a response.

        This is the primary method called by the Response Composer
        or Orchestrator before generating a response.
        """
        start = time.perf_counter()

        # Get effective trait values with context modifications
        base_traits = self._traits.get_all()
        modifiers = self._traits.modify_for_context(
            context.mood, context.emotional_intensity,
            context.relationship_days,
        )
        effective_traits = {
            name: max(0.0, min(1.0, base_traits.get(name, 0.5) + modifiers.get(name, 0.0)))
            for name in base_traits
        }

        # Get adaptation offsets
        offsets = self._adaptation.get_style_offsets(context.user_id)

        # Get style guidance
        style = await self._style.get_style(
            context, effective_traits, offsets,
        )

        # Get humor style
        humor_adjustment = self._adaptation.get_humor_adjustment(context.user_id)
        humor_style = await self._humor.get_humor_style(
            context,
            effective_traits.get("humor", 0.5),
            humor_adjustment,
        )

        # Get curiosity triggers
        curiosity_triggers = await self._curiosity.evaluate(context, effective_traits)
        trigger_values = [t.value for t in curiosity_triggers]

        # Check boundaries
        violations = await self._boundaries.check(context.user_message, context)
        boundary_ids = [v.id for v in violations]

        # Check for crisis (special handling)
        if any(v.id == "crisis_escalation" for v in violations):
            return self._crisis_guidance()

        # Generate behavioral guidance
        guidance = await self._behavior.get_guidance(
            context=context,
            traits=effective_traits,
            style=style,
            humor_style=humor_style,
            curiosity_triggers=trigger_values,
            active_boundaries=boundary_ids,
        )

        # Record interaction for adaptation
        await self._adaptation.record_interaction(
            context.user_id, context.user_message,
            {"intent": context.intent, "mood": context.mood},
        )

        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(
            "Personality guidance generated in %.1fms (approach=%s, depth=%s)",
            elapsed, guidance.emotional_approach, guidance.depth_level,
        )

        return guidance

    async def get_style(
        self,
        context: PersonalityContext,
    ) -> StyleGuidance:
        """Get communication style guidance only."""
        base_traits = self._traits.get_all()
        modifiers = self._traits.modify_for_context(
            context.mood, context.emotional_intensity,
            context.relationship_days,
        )
        effective_traits = {
            name: max(0.0, min(1.0, base_traits.get(name, 0.5) + modifiers.get(name, 0.0)))
            for name in base_traits
        }
        offsets = self._adaptation.get_style_offsets(context.user_id)
        return await self._style.get_style(context, effective_traits, offsets)

    async def check_boundaries(
        self,
        message: str,
        context: PersonalityContext,
    ) -> List[BoundaryRule]:
        """Check if a message would violate any boundaries."""
        return await self._boundaries.check(message, context)

    def get_trait(self, name: str) -> float:
        """Get the current value of a personality trait."""
        return self._traits.get(name)

    # ----------------------------------------------------------
    # Snapshot
    # ----------------------------------------------------------

    def get_snapshot(self, user_id: str) -> PersonalitySnapshot:
        """Get a complete personality snapshot for a user."""
        return PersonalitySnapshot(
            traits=self._traits.get_all(),
            humor_style=HumorStyle.WITTY,
            adaptation_summary=self._adaptation.get_style_offsets(user_id),
        )

    # ----------------------------------------------------------
    # Direct access to subsystems
    # ----------------------------------------------------------

    @property
    def traits(self) -> TraitManager:
        return self._traits

    @property
    def boundaries(self) -> BoundaryEngine:
        return self._boundaries

    @property
    def adaptation(self) -> AdaptationEngine:
        return self._adaptation

    @property
    def curiosity(self) -> CuriosityEngine:
        return self._curiosity

    @property
    def humor(self) -> HumorEngine:
        return self._humor

    @property
    def style_engine(self) -> StyleEngine:
        return self._style

    # ----------------------------------------------------------
    # Crisis handling
    # ----------------------------------------------------------

    def _crisis_guidance(self) -> BehaviorGuidance:
        """Generate guidance for crisis situations."""
        return BehaviorGuidance(
            response_texture=StyleGuidance().texture,
            emotional_approach="reassuring",
            depth_level="surface",
            should_use_humor=False,
            should_ask_followup=False,
            boundaries_active=["crisis_escalation"],
            metadata={"crisis": True, "crisis_response": self._boundaries.get_crisis_response()},
        )

    # ----------------------------------------------------------
    # Integration helpers
    # ----------------------------------------------------------

    def build_personality_context(
        self,
        user_message: str,
        user_id: str,
        emotional_state: Any = None,
        user_profile: Any = None,
        input_analysis: Any = None,
        **kwargs: Any,
    ) -> PersonalityContext:
        """
        Build a PersonalityContext from brain pipeline objects.

        This is a convenience method for the orchestrator.
        """
        mood = "comfortable_quiet"
        intensity = 0.5
        cycle_phase = None
        abandonment_stage = "normal"
        sexual_tension = 0.0
        bleed_active = None
        bleed_intensity = 0.0
        hours_since_contact = 0.0

        if emotional_state is not None:
            mood = getattr(emotional_state, "mood", mood)
            intensity = getattr(emotional_state, "intensity", intensity)
            cycle_phase = getattr(emotional_state, "cycle_phase", None)
            abandonment_stage = getattr(emotional_state, "abandonment_stage", "normal")
            sexual_tension = getattr(emotional_state, "sexual_tension", 0.0)
            bleed_active = getattr(emotional_state, "bleed_active", None)
            bleed_intensity = getattr(emotional_state, "bleed_intensity", 0.0)
            hours_since_contact = getattr(emotional_state, "hours_since_contact", 0.0)

        relationship_days = 0
        intimacy_level = 5
        sessions_count = 0
        if user_profile is not None:
            relationship_days = getattr(user_profile, "relationship_days", 0)
            intimacy_level = getattr(user_profile, "intimacy_level", 5)
            sessions_count = getattr(user_profile, "sessions_count", 0)

        intent = "casual_chat"
        sentiment = "neutral"
        if input_analysis is not None:
            intent = getattr(input_analysis, "intent", intent)
            if hasattr(intent, "value"):
                intent = intent.value
            sentiment = getattr(input_analysis, "sentiment", sentiment)
            if hasattr(sentiment, "value"):
                sentiment = sentiment.value

        return PersonalityContext(
            user_message=user_message,
            user_id=user_id,
            mood=mood,
            emotional_intensity=intensity,
            sentiment=sentiment,
            intent=intent,
            relationship_days=relationship_days,
            intimacy_level=intimacy_level,
            sessions_count=sessions_count,
            hours_since_contact=hours_since_contact,
            sexual_tension=sexual_tension,
            cycle_phase=cycle_phase,
            abandonment_stage=abandonment_stage,
            bleed_active=bleed_active,
            bleed_intensity=bleed_intensity,
            conversation_turn_count=kwargs.get("conversation_turn_count", 0),
            memories_available=kwargs.get("memories_available", 0),
            user_preferences=kwargs.get("user_preferences", {}),
            metadata=kwargs.get("metadata", {}),
        )
