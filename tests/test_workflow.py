from __future__ import annotations

from app.graph.workflow import MedicalConsultingWorkflow


def test_workflow_runs_end_to_end_in_mock_mode() -> None:
    state = MedicalConsultingWorkflow().invoke(
        "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。"
    )

    assert state["current_step"] == "completed"
    assert state["requirement"]["disease_area"] == "阿尔茨海默病"
    assert state["plan"]
    assert state["knowledge_results"]
    assert state["expert_results"]
    assert "Proposal 初稿" in state["proposal"]
    assert state.get("errors") == []
