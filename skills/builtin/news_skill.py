"""
News Skill — Future skill interface.

Fetches current news headlines.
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


class NewsSkill(BaseSkill):
    """
    Get current news headlines and articles.

    Uses DuckDuckGo news search as a lightweight backend.
    """

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="news",
            name="News",
            description="Get current news headlines and articles on any topic",
            category=SkillCategory.INFORMATION,
            version="1.0.0",
            required_permissions=[PermissionLevel.PUBLIC],
            supported_inputs=[
                SkillParameter(
                    name="topic",
                    type=InputType.STRING,
                    description="News topic (e.g., 'technology', 'sports', 'world')",
                    required=False,
                    default="general",
                ),
                SkillParameter(
                    name="max_results",
                    type=InputType.INTEGER,
                    description="Maximum number of results to return",
                    required=False,
                    default=5,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="headlines",
                    type=OutputType.TEXT,
                    description="News headlines and summaries",
                ),
            ],
            timeout_ms=20000.0,
            retry_policy=RetryPolicy(
                strategy=RetryStrategy.EXPONENTIAL,
                max_retries=2,
                base_delay_ms=1000.0,
            ),
            tags=["news", "headlines", "current events", "articles", "press"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        from langchain_community.tools import DuckDuckGoSearchRun

        topic = params.get("topic", "general")
        max_results = params.get("max_results", 5)

        search = DuckDuckGoSearchRun()
        result = search.invoke(f"latest {topic} news")
        return result

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        topic = params.get("topic", "general")
        return isinstance(topic, str) and len(topic.strip()) > 0
