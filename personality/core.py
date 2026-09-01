"""
Nyra Personality — Personality engine orchestrator.

Wraps the personality subsystem (traits, style, behavior,
adaptation, boundaries, curiosity, humor) with a clean
interface for the brain pipeline.
"""
import logging
from typing import Any

from personality.engine import PersonalityEngine

logger = logging.getLogger("nyra.personality")


class PersonalityEngineWrapper:
    """
    Unified personality engine wrapper.

    Delegates to PersonalityEngine for all personality operations.
    This is the primary interface for the brain pipeline.
    """

    def __init__(self) -> None:
        self._engine = PersonalityEngine()
        self._ready = False

    async def initialize(self) -> None:
        """Initialize the personality engine."""
        await self._engine.initialize()
        self._ready = True
        logger.info("PersonalityEngine initialized")

    async def shutdown(self) -> None:
        """Shut down the personality engine."""
        await self._engine.shutdown()
        self._ready = False
        logger.info("PersonalityEngine shut down")

    @property
    def is_ready(self) -> bool:
        return self._ready

    async def get_guidance(self, context: Any) -> Any:
        """Get behavioral guidance for a response."""
        return await self._engine.get_guidance(context)

    async def get_style(self, context: Any) -> Any:
        """Get communication style guidance."""
        return await self._engine.get_style(context)

    async def check_boundaries(self, message: str, context: Any) -> Any:
        """Check if a message would violate any boundaries."""
        return await self._engine.check_boundaries(message, context)

    def get_trait(self, name: str) -> float:
        """Get the current value of a personality trait."""
        return self._engine.get_trait(name)

    def get_snapshot(self, user_id: str) -> Any:
        """Get a complete personality snapshot for a user."""
        return self._engine.get_snapshot(user_id)

    def traits(self) -> Any:
        """Get direct access to the trait manager."""
        return self._engine.traits

    def boundaries(self) -> Any:
        """Get direct access to the boundary engine."""
        return self._engine.boundaries

    def adaptation(self) -> Any:
        """Get direct access to the adaptation engine."""
        return self._engine.adaptation

    def curiosity(self) -> Any:
        """Get direct access to the curiosity engine."""
        return self._engine.curiosity

    def humor(self) -> Any:
        """Get direct access to the humor engine."""
        return self._engine.humor

    def style_engine(self) -> Any:
        """Get direct access to the style engine."""
        return self._engine.style_engine