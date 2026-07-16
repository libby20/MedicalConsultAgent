from __future__ import annotations

from typing import Any

from app.config.settings import settings
from app.tools.expert_matching_tool import ExpertMatchingTool


class ExpertAgent:
    def __init__(self, matching_tool: ExpertMatchingTool | None = None) -> None:
        self.matching_tool = matching_tool or ExpertMatchingTool()

    def match(self, requirement: dict[str, Any]) -> list[dict[str, object]]:
        expert_requirements = requirement.get("expert_requirements") or []
        department = next(
            (item for item in expert_requirements if item.endswith("科") or item.endswith("门诊")),
            None,
        )
        return self.matching_tool.match(
            disease_area=str(requirement.get("disease_area") or ""),
            department=department,
            city=None,
            top_k=settings.top_k,
        )
