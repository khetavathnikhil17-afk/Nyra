"""
Nyra Personality Engine.

Provides stable behavioral traits that influence every response.
Does NOT generate responses — provides behavioral guidance to
the Brain Orchestrator before the LLM is invoked.
"""

from personality.adaptation import AdaptationEngine
from personality.behavior import BehaviorEngine
from personality.boundaries import BoundaryEngine
from personality.curiosity import CuriosityEngine
from personality.engine import PersonalityEngine
from personality.humor import HumorEngine
from personality.interfaces import (
    AdaptationProfile,
    BehaviorGuidance,
    BoundaryRule,
    BoundaryType,
    CuriosityTrigger,
    HumorStyle,
    PersonalityContext,
    PersonalitySnapshot,
    ResponseTexture,
    StyleGuidance,
    TraitValue,
)
from personality.style import StyleEngine
from personality.traits import TraitManager

__all__ = [
    # Engine
    "PersonalityEngine",
    # Subsystems
    "TraitManager",
    "StyleEngine",
    "BehaviorEngine",
    "AdaptationEngine",
    "BoundaryEngine",
    "CuriosityEngine",
    "HumorEngine",
    # Types
    "PersonalityContext",
    "BehaviorGuidance",
    "StyleGuidance",
    "TraitValue",
    "BoundaryRule",
    "BoundaryType",
    "CuriosityTrigger",
    "HumorStyle",
    "ResponseTexture",
    "AdaptationProfile",
    "PersonalitySnapshot",
]
