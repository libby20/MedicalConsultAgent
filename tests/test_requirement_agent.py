from __future__ import annotations

from app.agents.requirement_agent import RequirementAgent


def test_requirement_agent_outputs_required_fields() -> None:
    result = RequirementAgent().analyze(
        "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。"
    )

    for field in [
        "client_type",
        "disease_area",
        "project_type",
        "research_topics",
        "target_market",
        "expert_requirements",
        "risk_tags",
    ]:
        assert field in result
    assert result["disease_area"] == "阿尔茨海默病"
    assert "竞品分析" in result["research_topics"]
