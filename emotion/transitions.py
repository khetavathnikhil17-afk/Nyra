"""
Affective Intelligence Engine — Emotional Transitions.

Implements smooth transitions between emotional states instead
of abrupt changes. Supports configurable transition rules for
different emotion-to-emotion paths.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from emotion.interfaces import (
    AffectiveConfig,
    EmotionCategory,
    EmotionVector,
    TransitionRule,
    TransitionType,
)

logger = logging.getLogger("nyra.emotion.transitions")


# Default transition rules for common emotion paths
_DEFAULT_TRANSITIONS: List[TransitionRule] = [
    TransitionRule(
        source=EmotionCategory.NEUTRAL,
        target=EmotionCategory.JOY,
        transition_type=TransitionType.GRADUAL,
        speed=0.4,
        max_delta=0.3,
    ),
    TransitionRule(
        source=EmotionCategory.NEUTRAL,
        target=EmotionCategory.SADNESS,
        transition_type=TransitionType.GRADUAL,
        speed=0.3,
        max_delta=0.25,
    ),
    TransitionRule(
        source=EmotionCategory.JOY,
        target=EmotionCategory.SADNESS,
        transition_type=TransitionType.GRADUAL,
        speed=0.2,       # Slow transition — happy to sad is gradual
        max_delta=0.15,
    ),
    TransitionRule(
        source=EmotionCategory.SADNESS,
        target=EmotionCategory.JOY,
        transition_type=TransitionType.GRADUAL,
        speed=0.25,
        max_delta=0.2,
    ),
    TransitionRule(
        source=EmotionCategory.JOY,
        target=EmotionCategory.ANGER,
        transition_type=TransitionType.SPIKE,
        speed=0.6,       # Anger can spike quickly
        max_delta=0.5,
    ),
    TransitionRule(
        source=EmotionCategory.ANGER,
        target=EmotionCategory.CALM
        if False
        else EmotionCategory.NEUTRAL,
        transition_type=TransitionType.DECAY,
        speed=0.15,      # Anger decays slowly
        max_delta=0.2,
    ),
    TransitionRule(
        source=EmotionCategory.FEAR,
        target=EmotionCategory.TRUST,
        transition_type=TransitionType.GRADUAL,
        speed=0.2,
        max_delta=0.15,
    ),
    TransitionRule(
        source=EmotionCategory.TRUST,
        target=EmotionCategory.JOY,
        transition_type=TransitionType.GRADUAL,
        speed=0.35,
        max_delta=0.25,
    ),
    TransitionRule(
        source=EmotionCategory.ANTICIPATION,
        target=EmotionCategory.JOY,
        transition_type=TransitionType.GRADUAL,
        speed=0.4,
        max_delta=0.3,
    ),
    TransitionRule(
        source=EmotionCategory.ANTICIPATION,
        target=EmotionCategory.FEAR,
        transition_type=TransitionType.GRADUAL,
        speed=0.3,
        max_delta=0.2,
    ),
]


class TransitionEngine:
    """
    Manages smooth emotional transitions.

    Ensures emotional changes happen gradually rather than
    abruptly, with configurable speed and limits per transition path.
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._rules: Dict[tuple, TransitionRule] = {}
        self._load_defaults()

    def _load_defaults(self) -> None:
        """Load default transition rules."""
        for rule in _DEFAULT_TRANSITIONS:
            key = (rule.source, rule.target)
            self._rules[key] = rule

    def add_rule(self, rule: TransitionRule) -> None:
        """Add or replace a transition rule."""
        key = (rule.source, rule.target)
        self._rules[key] = rule

    def remove_rule(
        self,
        source: EmotionCategory,
        target: EmotionCategory,
    ) -> bool:
        """Remove a transition rule."""
        key = (source, target)
        if key in self._rules:
            del self._rules[key]
            return True
        return False

    def get_rule(
        self,
        source: EmotionCategory,
        target: EmotionCategory,
    ) -> Optional[TransitionRule]:
        """Get the transition rule for a specific path."""
        return self._rules.get((source, target))

    def compute_transition(
        self,
        current: EmotionVector,
        target: EmotionVector,
        current_category: EmotionCategory,
        target_category: EmotionCategory,
    ) -> EmotionVector:
        """
        Compute the next step in an emotional transition.

        Uses exponential moving average (EMA) smoothing to ensure
        smooth transitions between emotional states.

        Args:
            current: Current emotion vector.
            target: Desired target emotion vector.
            current_category: Current emotion category.
            target_category: Target emotion category.

        Returns:
            The intermediate emotion vector for the next step.
        """
        # Find the rule for this transition
        rule = self._rules.get((current_category, target_category))

        if rule is None:
            # No specific rule — use default gradual transition
            speed = self._config.transition_speed
            max_delta = self._config.max_intensity_delta
            transition_type = TransitionType.GRADUAL
        else:
            speed = rule.speed
            max_delta = rule.max_delta
            transition_type = rule.transition_type

        # Compute interpolation factor (0.0 = stay, 1.0 = instant jump)
        alpha = self._compute_alpha(speed, transition_type)

        # Interpolate each dimension
        new_valence = self._interpolate(
            current.valence, target.valence, alpha, max_delta,
        )
        new_arousal = self._interpolate(
            current.arousal, target.arousal, alpha, max_delta,
        )
        new_dominance = self._interpolate(
            current.dominance, target.dominance, alpha, max_delta,
        )

        return EmotionVector(
            valence=new_valence,
            arousal=new_arousal,
            dominance=new_dominance,
        )

    def _compute_alpha(
        self,
        speed: float,
        transition_type: TransitionType,
    ) -> float:
        """
        Compute interpolation alpha based on speed and type.

        Alpha ranges from 0.0 (no change) to 1.0 (instant).
        """
        # Speed is 0.0=instant to 1.0=very slow
        # We invert so higher speed = slower transition
        base_alpha = 1.0 - speed

        type_modifiers = {
            TransitionType.GRADUAL: 1.0,
            TransitionType.ABRUPT: 2.0,
            TransitionType.DECAY: 0.5,
            TransitionType.SPIKE: 1.5,
            TransitionType.OSCILLATING: 0.8,
        }

        modifier = type_modifiers.get(transition_type, 1.0)
        return max(0.05, min(0.95, base_alpha * modifier))

    def _interpolate(
        self,
        current: float,
        target: float,
        alpha: float,
        max_delta: float,
    ) -> float:
        """
        Interpolate a single dimension with delta clamping.

        Uses EMA-style smoothing: new = current + alpha * (target - current)
        Clamped to max_delta to prevent sudden jumps.
        """
        raw_delta = (target - current) * alpha
        clamped_delta = max(-max_delta, min(max_delta, raw_delta))
        return current + clamped_delta

    def should_apply_transition(
        self,
        current_category: EmotionCategory,
        target_category: EmotionCategory,
    ) -> bool:
        """Check if a transition should be applied (vs instant)."""
        if current_category == target_category:
            return False

        rule = self._rules.get((current_category, target_category))
        if rule is None:
            return True  # Default: apply gradual transition

        return rule.enabled

    def get_all_rules(self) -> List[TransitionRule]:
        """Get all configured transition rules."""
        return list(self._rules.values())

    def get_default_speed(self) -> float:
        """Get the default transition speed."""
        return self._config.transition_speed
