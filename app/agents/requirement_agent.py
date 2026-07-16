from __future__ import annotations

from typing import Any

from app.models.schemas import Requirement
from app.prompts.requirement_prompt import REQUIREMENT_SYSTEM_PROMPT
from app.services.llm_service import LLMService
from app.tools.classification_tool import ClassificationTool


class RequirementAgent:
    def __init__(
        self,
        classification_tool: ClassificationTool | None = None,
        llm_service: LLMService | None = None,
    ) -> None:
        self.classification_tool = classification_tool or ClassificationTool()
        self.llm_service = llm_service or LLMService()

    def analyze(self, text: str) -> dict[str, Any]:
        llm_result = self.llm_service.chat_json(
            REQUIREMENT_SYSTEM_PROMPT,
            f"请结构化以下客户需求：\n{text}",
            schema_model=Requirement,
            agent_name="RequirementAgent",
        )
        if llm_result:
            requirement = Requirement(**llm_result)
        else:
            requirement = self._mock_analyze(text)
        classification = self.classification_tool.classify(text)
        requirement.classification = classification
        if classification.get("risk_tags"):
            requirement.risk_tags = sorted(
                set(requirement.risk_tags + list(classification["risk_tags"]))
            )
        return requirement.model_dump()

    def _mock_analyze(self, text: str) -> Requirement:
        disease_area = self._find_first(
            text, ["阿尔茨海默病", "糖尿病", "肺癌", "乳腺癌", "高血压"], "未明确疾病领域"
        )
        project_type = self._find_first(
            text, ["市场研究", "市场准入", "竞品分析", "专家访谈"], "综合咨询研究"
        )
        topics = self._extract_topics(text)
        departments = {
            "阿尔茨海默病": ["神经内科", "记忆门诊", "阿尔茨海默病"],
            "糖尿病": ["内分泌科", "糖尿病"],
            "肺癌": ["肿瘤内科", "肺癌"],
        }
        return Requirement(
            client_type="药企" if "药企" in text else "医疗健康客户",
            disease_area=disease_area,
            project_type=project_type,
            research_topics=topics,
            target_market="中国" if "中国" in text else "未明确市场",
            expert_requirements=departments.get(disease_area, [disease_area]),
            risk_tags=[],
        )

    def _extract_topics(self, text: str) -> list[str]:
        topic_map = {
            "患者规模": ["患者规模", "患者数量", "流行病学"],
            "竞品分析": ["竞品", "竞争格局", "市场格局"],
            "市场准入政策": ["准入", "医保", "政策", "集采"],
            "专家访谈": ["访谈", "专家"],
            "诊疗路径": ["诊疗路径", "处方路径"],
        }
        topics = [
            topic
            for topic, keywords in topic_map.items()
            if any(keyword in text for keyword in keywords)
        ]
        return topics or ["客户需求澄清", "案头资料检索", "专家访谈"]

    def _find_first(self, text: str, candidates: list[str], default: str) -> str:
        for candidate in candidates:
            if candidate in text:
                return candidate
        return default
