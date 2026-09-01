"""
Weather Skill — Wraps existing get_weather tool.

Fetches weather information for any city using wttr.in.
"""

from __future__ import annotations

from typing import Any, Dict

from skills.base import BaseSkill
from skills.context import SkillContext
from skills.interfaces import (
    InputType,
    OutputType,
    PermissionLevel,
    SkillCategory,
    SkillMetadata,
    SkillParameter,
    SkillOutput,
    RetryPolicy,
    RetryStrategy,
)
from skills.result import SkillResult


class WeatherSkill(BaseSkill):
    """
    Get current weather for any city.

    Wraps the existing get_weather tool without modifying it.
    """

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="weather",
            name="Weather",
            description="Get current weather conditions for any city worldwide",
            category=SkillCategory.UTILITY,
            version="1.0.0",
            required_permissions=[PermissionLevel.PUBLIC],
            supported_inputs=[
                SkillParameter(
                    name="city",
                    type=InputType.STRING,
                    description="City name (e.g., 'Paris', 'New York', 'Tokyo')",
                    required=True,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="weather",
                    type=OutputType.TEXT,
                    description="Human-readable weather information",
                ),
            ],
            timeout_ms=15000.0,
            retry_policy=RetryPolicy(
                strategy=RetryStrategy.EXPONENTIAL,
                max_retries=2,
                base_delay_ms=1000.0,
            ),
            tags=["weather", "temperature", "forecast", "climate", "outdoor"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        import requests

        city = params["city"]
        response = requests.get(
            f"https://wttr.in/{city}?format=3",
            timeout=10,
        )
        response.raise_for_status()
        return response.text.strip()

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        city = params.get("city")
        return isinstance(city, str) and len(city.strip()) > 0
