"""
Web Search Skill — Wraps existing search_web tool.

Searches the web using DuckDuckGo.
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


class WebSearchSkill(BaseSkill):
    """
    Search the web for information.

    Wraps the existing search_web tool without modifying it.
    """

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="web_search",
            name="Web Search",
            description="Search the web for information on any topic",
            category=SkillCategory.INFORMATION,
            version="1.0.0",
            required_permissions=[PermissionLevel.PUBLIC],
            supported_inputs=[
                SkillParameter(
                    name="query",
                    type=InputType.STRING,
                    description="Search query (e.g., 'latest AI news', 'Python tutorials')",
                    required=True,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="results",
                    type=OutputType.TEXT,
                    description="Search results text",
                ),
            ],
            timeout_ms=20000.0,
            retry_policy=RetryPolicy(
                strategy=RetryStrategy.EXPONENTIAL,
                max_retries=2,
                base_delay_ms=1500.0,
            ),
            tags=["search", "web", "google", "lookup", "find", "information", "research"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        from langchain_community.tools import DuckDuckGoSearchRun

        query = params["query"]
        search = DuckDuckGoSearchRun()
        result = search.invoke(query)
        return result

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        query = params.get("query")
        return isinstance(query, str) and len(query.strip()) > 0
