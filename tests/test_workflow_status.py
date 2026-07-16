from __future__ import annotations

from typing import Any

import pytest

from app.graph.workflow import MedicalConsultingWorkflow


class FailingRequirementAgent:
    def analyze(self, _: str) -> dict[str, Any]:
        raise RuntimeError("requirement failed")


class FailingKnowledgeAgent:
    def retrieve(self, _: dict[str, Any], __: list[dict[str, Any]]) -> dict[str, Any]:
        raise RuntimeError("knowledge failed")


def test_core_node_failure_returns_failed_status() -> None:
    workflow = MedicalConsultingWorkflow()
    workflow.requirement_agent = FailingRequirementAgent()  # type: ignore[assignment]

    state = workflow.invoke(
        "某药企计划开展阿尔茨海默病市场研究和专家访谈。",
        request_id="core-failure-request",
    )

    assert state["request_id"] == "core-failure-request"
    assert state["status"] == "failed"
    assert state["current_step"] == "requirement_analysis"
    assert state["errors"][0]["error_code"] == "REQUIREMENT_ANALYSIS_FAILED"
    assert state["errors"][0]["node_name"] == "requirement_analysis"
    assert state["errors"][0]["retryable"] is False


def test_degradable_node_failure_returns_partial_success() -> None:
    workflow = MedicalConsultingWorkflow()
    workflow.knowledge_agent = FailingKnowledgeAgent()  # type: ignore[assignment]

    state = workflow.invoke(
        "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。",
        request_id="partial-success-request",
    )

    assert state["request_id"] == "partial-success-request"
    assert state["status"] == "partial_success"
    assert state["current_step"] == "completed"
    assert state["proposal"]
    assert state["expert_results"]
    assert state["errors"][0]["error_code"] == "KNOWLEDGE_RETRIEVAL_FAILED"
    assert state["errors"][0]["node_name"] == "knowledge_retrieval"
    assert state["errors"][0]["retryable"] is True
    assert state["errors"][0]["timestamp"]


def test_workflow_error_has_expected_shape() -> None:
    workflow = MedicalConsultingWorkflow()
    workflow.knowledge_agent = FailingKnowledgeAgent()  # type: ignore[assignment]

    state = workflow.invoke(
        "某药企计划开展阿尔茨海默病市场研究和专家访谈。",
        request_id="error-shape-request",
    )

    assert set(state["errors"][0]) == {
        "error_code",
        "node_name",
        "message",
        "retryable",
        "timestamp",
    }
    assert "knowledge failed" in state["errors"][0]["message"]
