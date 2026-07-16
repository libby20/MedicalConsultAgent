from __future__ import annotations


class ClassificationTool:
    def classify(self, text: str) -> dict[str, object]:
        disease_area = self._match_first(
            text,
            ["阿尔茨海默病", "糖尿病", "肺癌", "乳腺癌", "高血压", "帕金森病"],
            default="未明确疾病领域",
        )
        project_type = self._match_first(
            text,
            ["市场研究", "市场准入", "竞品分析", "专家访谈", "患者旅程", "商业化策略"],
            default="综合咨询研究",
        )
        risk_tags = []
        if any(keyword in text for keyword in ["诊断", "治疗建议", "患者个人信息", "处方"]):
            risk_tags.append("medical_or_privacy_review_required")
        return {
            "primary_category": "医疗咨询",
            "disease_area": disease_area,
            "project_type": project_type,
            "confidence": 0.82 if disease_area != "未明确疾病领域" else 0.55,
            "risk_tags": risk_tags,
        }

    def _match_first(self, text: str, candidates: list[str], default: str) -> str:
        for candidate in candidates:
            if candidate in text:
                return candidate
        return default
