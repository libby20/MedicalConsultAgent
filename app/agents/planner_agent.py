from __future__ import annotations

from typing import Any

from app.models.schemas import PlanTask


class PlannerAgent:
    def plan(self, requirement: dict[str, Any]) -> list[dict[str, str]]:
        tasks: list[PlanTask] = []
        disease_area = requirement.get("disease_area") or "目标疾病"
        topics = requirement.get("research_topics") or ["客户需求澄清"]
        for index, topic in enumerate(topics, start=1):
            tasks.append(
                PlanTask(
                    task_id=f"task_{index}",
                    task_type="knowledge_retrieval",
                    description=f"检索{disease_area}{topic}相关内部资料",
                )
            )

        tasks.append(
            PlanTask(
                task_id=f"task_{len(tasks) + 1}",
                task_type="expert_matching",
                description=f"匹配{disease_area}及相关科室专家",
            )
        )
        tasks.append(
            PlanTask(
                task_id=f"task_{len(tasks) + 1}",
                task_type="proposal_generation",
                description="生成医疗咨询项目 Proposal 初稿",
            )
        )
        return [task.model_dump() for task in tasks]
