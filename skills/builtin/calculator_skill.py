"""
Calculator Skill — Future skill interface.

Performs mathematical calculations.
"""

from __future__ import annotations

import re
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
)
from skills.result import SkillResult


class CalculatorSkill(BaseSkill):
    """
    Perform mathematical calculations.

    Supports basic arithmetic and common math functions.
    """

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="calculator",
            name="Calculator",
            description="Perform mathematical calculations and conversions",
            category=SkillCategory.UTILITY,
            version="1.0.0",
            required_permissions=[PermissionLevel.PUBLIC],
            supported_inputs=[
                SkillParameter(
                    name="expression",
                    type=InputType.STRING,
                    description="Mathematical expression (e.g., '2 + 2', 'sqrt(144)')",
                    required=True,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="result",
                    type=OutputType.TEXT,
                    description="Calculation result",
                ),
            ],
            timeout_ms=5000.0,
            tags=["math", "calculate", "compute", "arithmetic", "converter"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        import math

        expression = params["expression"]

        # Safe math evaluation — only allow math functions
        allowed_names = {
            k: v for k, v in math.__dict__.items()
            if not k.startswith("_")
        }
        allowed_names.update({
            "abs": abs, "round": round, "min": min, "max": max,
            "sum": sum, "pow": pow, "int": int, "float": float,
        })

        # Remove potentially dangerous patterns
        sanitized = re.sub(r'__\w+__', '', expression)

        try:
            result = eval(sanitized, {"__builtins__": {}}, allowed_names)
            return str(result)
        except Exception as e:
            return f"Calculation error: {e}"

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        expression = params.get("expression")
        return isinstance(expression, str) and len(expression.strip()) > 0
