from __future__ import annotations

try:
    from fastapi import APIRouter, Request
except ImportError:  # pragma: no cover
    APIRouter = None  # type: ignore[assignment]

from app.graph.workflow import MedicalConsultingWorkflow
from app.models.schemas import (
    AgentRunRequest,
    AgentRunResponse,
    ExpertMatchRequest,
    KnowledgeSearchRequest,
)
from app.tools.expert_matching_tool import ExpertMatchingTool
from app.tools.knowledge_search_tool import KnowledgeSearchTool

router = APIRouter() if APIRouter else None


if router:

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.post("/api/v1/agent/run", response_model=AgentRunResponse)
    def run_agent(payload: AgentRunRequest, request: Request) -> AgentRunResponse:
        request_id = getattr(request.state, "request_id", None)
        state = MedicalConsultingWorkflow().invoke(payload.query, request_id=request_id)
        return AgentRunResponse(
            request_id=state["request_id"],
            requirement=state.get("requirement", {}),
            plan=state.get("plan", []),
            knowledge_results=state.get("knowledge_results", []),
            retrieval_responses=state.get("retrieval_responses", []),
            knowledge_no_answer=bool(state.get("knowledge_no_answer", False)),
            expert_results=state.get("expert_results", []),
            proposal=state.get("proposal", ""),
            status=state.get("status", "failed"),
            errors=state.get("errors", []),
        )

    @router.post("/api/v1/knowledge/search")
    def search_knowledge(payload: KnowledgeSearchRequest) -> dict[str, object]:
        response = KnowledgeSearchTool().search_response(
            payload.query,
            top_k=payload.top_k,
            min_score=payload.min_score,
            disease_area=payload.disease_area,
            project_type=payload.project_type,
            document_types=payload.document_types,
            access_levels=payload.access_levels,
        )
        return {
            "results": [evidence.to_legacy_dict() for evidence in response.evidences],
            "retrieval_response": response.model_dump(mode="json"),
            "disclaimer": "知识库内容为演示数据，不代表真实医疗数据。",
        }

    @router.post("/api/v1/experts/match")
    def match_experts(payload: ExpertMatchRequest) -> dict[str, object]:
        return {
            "results": ExpertMatchingTool().match(
                disease_area=payload.disease_area,
                department=payload.department,
                city=payload.city,
                top_k=payload.top_k,
            ),
            "disclaimer": "专家信息为模拟数据，不代表真实医生或真实医疗机构。",
        }
