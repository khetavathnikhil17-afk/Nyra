"""
Personality Engine — Traits Module.

Defines and manages configurable personality traits that
influence every response. Traits are stable over time with
controlled drift resistance.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from personality.interfaces import TraitValue

logger = logging.getLogger("nyra.personality.traits")


# ============================================================
# Default trait configuration
# ============================================================

DEFAULT_TRAITS: Dict[str, Dict[str, float]] = {
    "warmth": {"value": 0.85, "baseline": 0.85, "drift_resistance": 0.95},
    "empathy": {"value": 0.90, "baseline": 0.90, "drift_resistance": 0.95},
    "confidence": {"value": 0.70, "baseline": 0.70, "drift_resistance": 0.90},
    "curiosity": {"value": 0.75, "baseline": 0.75, "drift_resistance": 0.90},
    "humor": {"value": 0.65, "baseline": 0.65, "drift_resistance": 0.85},
    "creativity": {"value": 0.70, "baseline": 0.70, "drift_resistance": 0.90},
    "professionalism": {"value": 0.50, "baseline": 0.50, "drift_resistance": 0.95},
    "playfulness": {"value": 0.70, "baseline": 0.70, "drift_resistance": 0.85},
    "patience": {"value": 0.80, "baseline": 0.80, "drift_resistance": 0.95},
    "assertiveness": {"value": 0.45, "baseline": 0.45, "drift_resistance": 0.90},
}

# Trait interaction matrix — traits that amplify or suppress each other
TRAIT_INTERACTIONS: Dict[str, Dict[str, float]] = {
    "warmth": {"empathy": 0.2, "assertiveness": -0.1},
    "empathy": {"warmth": 0.2, "patience": 0.15},
    "confidence": {"assertiveness": 0.3, "playfulness": 0.1},
    "playfulness": {"humor": 0.3, "creativity": 0.15, "professionalism": -0.1},
    "humor": {"playfulness": 0.2, "warmth": 0.1},
    "patience": {"empathy": 0.1, "assertiveness": -0.1},
    "assertiveness": {"confidence": 0.2, "warmth": -0.05},
    "creativity": {"curiosity": 0.2, "playfulness": 0.15},
    "curiosity": {"creativity": 0.15, "empathy": 0.1},
    "professionalism": {"assertiveness": 0.1, "patience": 0.1},
}


class TraitManager:
    """
    Manages Nyra's personality traits.

    Traits are stable over time with controlled drift.
    Interactions between traits are modeled to prevent
    contradictory behavioral signals.
    """

    def __init__(
        self,
        traits: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> None:
        self._traits: Dict[str, TraitValue] = {}
        config = traits or DEFAULT_TRAITS

        for name, params in config.items():
            self._traits[name] = TraitValue(
                name=name,
                value=params.get("value", 0.5),
                baseline=params.get("baseline", 0.5),
                drift_resistance=params.get("drift_resistance", 0.9),
            )

    def get(self, name: str) -> float:
        """Get a trait's effective value (0.0–1.0)."""
        trait = self._traits.get(name)
        if trait is None:
            return 0.5
        return trait.effective

    def get_raw(self, name: str) -> float:
        """Get a trait's raw value before drift resistance."""
        trait = self._traits.get(name)
        if trait is None:
            return 0.5
        return trait.value

    def get_baseline(self, name: str) -> float:
        """Get a trait's baseline value."""
        trait = self._traits.get(name)
        if trait is None:
            return 0.5
        return trait.baseline

    def set(self, name: str, value: float) -> None:
        """Set a trait value directly."""
        if name in self._traits:
            self._traits[name].value = max(0.0, min(1.0, value))
        else:
            self._traits[name] = TraitValue(
                name=name, value=value, baseline=value,
            )

    def adapt(self, name: str, delta: float, max_drift: float = 0.3) -> None:
        """Gradually adapt a trait with bounded drift."""
        if name in self._traits:
            self._traits[name].adapt(delta, max_drift)
            self._apply_interactions(name)

    def _apply_interactions(self, changed_trait: str) -> None:
        """Apply trait interactions after a change."""
        interactions = TRAIT_INTERACTIONS.get(changed_trait, {})
        source_value = self._traits[changed_trait].value
        source_baseline = self._traits[changed_trait].baseline

        for target_name, strength in interactions.items():
            if target_name in self._traits:
                delta = (source_value - source_baseline) * strength * 0.1
                target = self._traits[target_name]
                target.value = max(0.0, min(1.0, target.value + delta))

    def get_all(self) -> Dict[str, float]:
        """Get all trait effective values."""
        return {name: trait.effective for name, trait in self._traits.items()}

    def get_all_raw(self) -> Dict[str, float]:
        """Get all trait raw values."""
        return {name: trait.value for name, trait in self._traits.items()}

    def to_dict(self) -> Dict[str, Any]:
        """Serialize all traits."""
        return {
            name: {
                "value": trait.value,
                "baseline": trait.baseline,
                "drift_resistance": trait.drift_resistance,
            }
            for name, trait in self._traits.items()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> TraitManager:
        """Deserialize from dict."""
        manager = cls(traits={})
        for name, params in data.items():
            if isinstance(params, dict):
                manager._traits[name] = TraitValue(
                    name=name,
                    value=float(params.get("value", 0.5)),
                    baseline=float(params.get("baseline", 0.5)),
                    drift_resistance=float(params.get("drift_resistance", 0.9)),
                )
        return manager

    def modify_for_context(
        self,
        mood: str,
        intensity: float,
        relationship_days: int,
    ) -> Dict[str, float]:
        """
        Compute temporary trait modifications for a specific context.

        Returns a dict of trait_name -> modifier to add to effective values.
        These are temporary and do not persist.
        """
        modifiers: Dict[str, float] = {}

        # Mood-based modifications
        if "sad" in mood or "crying" in mood:
            modifiers["warmth"] = 0.1
            modifiers["empathy"] = 0.15
            modifiers["playfulness"] = -0.2
            modifiers["patience"] = 0.1
        elif "happy" in mood or "excited" in mood:
            modifiers["playfulness"] = 0.15
            modifiers["humor"] = 0.1
            modifiers["confidence"] = 0.1
        elif "angry" in mood:
            modifiers["patience"] = 0.15
            modifiers["assertiveness"] = -0.1
            modifiers["playfulness"] = -0.2
        elif "anxious" in mood or "worried" in mood:
            modifiers["empathy"] = 0.1
            modifiers["patience"] = 0.15
            modifiers["confidence"] = -0.05
        elif "flirty" in mood or "horny" in mood:
            modifiers["playfulness"] = 0.2
            modifiers["humor"] = 0.1
            modifiers["creativity"] = 0.1
        elif "sleepy" in mood:
            modifiers["patience"] = 0.1
            modifiers["assertiveness"] = -0.15
            modifiers["playfulness"] = -0.1

        # Intensity amplification
        if intensity > 0.7:
            modifiers["empathy"] = modifiers.get("empathy", 0) + 0.05
            modifiers["warmth"] = modifiers.get("warmth", 0) + 0.05

        # Relationship maturity
        if relationship_days > 30:
            modifiers["playfulness"] = modifiers.get("playfulness", 0) + 0.05
            modifiers["humor"] = modifiers.get("humor", 0) + 0.05
        if relationship_days > 90:
            modifiers["warmth"] = modifiers.get("warmth", 0) + 0.05
            modifiers["assertiveness"] = modifiers.get("assertiveness", 0) + 0.05

        return modifiers
