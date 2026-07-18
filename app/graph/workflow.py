from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from app.agents.expert_agent import ExpertAgent
from app.agents.knowledge_agent import KnowledgeAgent
from app.agents.planner_agent import PlannerAgent
from app.agents.proposal_agent import ProposalAgent
from app.agents.requirement_agent import RequirementAgent
from app.graph.state import AgentState, WorkflowError
from app.utils.exceptions import ExternalServiceError
from app.utils.logger import get_logger
from app.utils.request_context import get_request_id, reset_request_id, set_request_id

logger = get_logger(__name__)

NODE_POLICIES: dict[str, dict[str, object]] = {
    "requirement_analysis": {
        "core": True,
        "retryable": False,
        "error_code": "REQUIREMENT_ANALYSIS_FAILED",
    },
    "task_planning": {
        "core": True,
        "retryable": False,
        "error_code": "TASK_PLANNING_FAILED",
    },
    "knowledge_retrieval": {
        "core": False,
        "retryable": True,
        "error_code": "KNOWLEDGE_RETRIEVAL_FAILED",
    },
    "expert_matching": {
        "core": False,
        "retryable": True,
        "error_code": "EXPERT_MATCHING_FAILED",
    },
    "proposal_generation": {
        "core": True,
        "retryable": True,
        "error_code": "PROPOSAL_GENERATION_FAILED",
    },
}


class MedicalConsultingWorkflow:
    def __init__(self) -> None:
        self.requirement_agent = RequirementAgent()
        self.planner_agent = PlannerAgent()
        self.knowledge_agent = KnowledgeAgent()
        self.expert_agent = ExpertAgent()
        self.proposal_agent = ProposalAgent()
        self.app = self._build_graph()

    def invoke(self, query: str, request_id: str | None = None) -> AgentState:
        workflow_request_id = request_id or str(uuid4())
        context_token = None
        if get_request_id() == "-":
            context_token = set_request_id(workflow_request_id)
        initial_state: AgentState = {
            "request_id": workflow_request_id,
            "user_query": query,
            "current_step": "pending",
            "status": "running",
            "errors": [],
        }
        try:
            return self.app.invoke(initial_state)
        finally:
            if context_token is not None:
                reset_request_id(context_token)

    def analyze_requirement(self, state: AgentState) -> AgentState:
        return self._guard_node(
            state,
            "requirement_analysis",
            lambda current: {
                **current,
                "requirement": self.requirement_agent.analyze(current["user_query"]),
                "current_step": "requirement_analysis",
                "status": "running",
            },
        )

    def plan_tasks(self, state: AgentState) -> AgentState:
        return self._guard_node(
            state,
            "task_planning",
            lambda current: {
                **current,
                "plan": self.planner_agent.plan(current.get("requirement", {})),
                "current_step": "task_planning",
                "status": "running",
            },
        )

    def retrieve_knowledge(self, state: AgentState) -> AgentState:
        def run(current: AgentState) -> AgentState:
            retrieval = self.knowledge_agent.retrieve(
                current.get("requirement", {}), current.get("plan", [])
            )
            return {
                **current,
                "retrieval_queries": retrieval["retrieval_queries"],
                "knowledge_results": retrieval["knowledge_results"],
                "retrieval_responses": retrieval.get("retrieval_responses", []),
                "knowledge_no_answer": retrieval.get("knowledge_no_answer", False),
                "current_step": "knowledge_retrieval",
                "status": "running",
            }

        return self._guard_node(state, "knowledge_retrieval", run)

    def match_experts(self, state: AgentState) -> AgentState:
        return self._guard_node(
            state,
            "expert_matching",
            lambda current: {
                **current,
                "expert_results": self.expert_agent.match(current.get("requirement", {})),
                "current_step": "expert_matching",
                "status": "running",
            },
        )

    def generate_proposal(self, state: AgentState) -> AgentState:
        def run(current: AgentState) -> AgentState:
            final_status = "partial_success" if current.get("errors") else "completed"
            return {
                **current,
                "proposal": self.proposal_agent.generate(
                    current["user_query"],
                    current.get("requirement", {}),
                    current.get("plan", []),
                    current.get("knowledge_results", []),
                    current.get("expert_results", []),
                    knowledge_no_answer=bool(current.get("knowledge_no_answer", False)),
                ),
                "current_step": "completed",
                "status": final_status,
            }

        return self._guard_node(state, "proposal_generation", run)

    def _guard_node(
        self,
        state: AgentState,
        step: str,
        handler: Callable[[AgentState], AgentState],
    ) -> AgentState:
        if state.get("status") == "failed":
            logger.info(
                "workflow_node_skipped",
                extra={
                    "event": "workflow_node_skipped",
                    "node_name": step,
                    "status": "failed",
                },
            )
            return state

        start_time = perf_counter()
        logger.info(
            "workflow_node_started",
            extra={
                "event": "workflow_node_started",
                "node_name": step,
                "status": state.get("status", "running"),
            },
        )
        try:
            next_state = handler(state)
            logger.info(
                "workflow_node_completed",
                extra={
                    "event": "workflow_node_completed",
                    "node_name": step,
                    "status": next_state.get("status", "running"),
                    "duration_ms": round((perf_counter() - start_time) * 1000, 2),
                },
            )
            return next_state
        except Exception as exc:  # pragma: no cover - exercised through API behavior.
            error = self._build_error(step, exc)
            next_status = "failed" if self._is_core_node(step) else "partial_success"
            logger.exception(
                "workflow_node_failed",
                extra={
                    "event": "workflow_node_failed",
                    "node_name": step,
                    "status": next_status,
                    "error_code": error["error_code"],
                    "retryable": error["retryable"],
                    "duration_ms": round((perf_counter() - start_time) * 1000, 2),
                },
            )
            errors = list(state.get("errors", []))
            errors.append(error)
            return {**state, "current_step": step, "errors": errors, "status": next_status}

    def _is_core_node(self, step: str) -> bool:
        return bool(NODE_POLICIES.get(step, {}).get("core", True))

    def _build_error(self, step: str, exc: Exception) -> WorkflowError:
        policy = NODE_POLICIES.get(step, {})
        error_code = str(policy.get("error_code", "WORKFLOW_NODE_FAILED"))
        retryable = bool(policy.get("retryable", False))
        llm_error = getattr(exc, "error", None)
        if llm_error is not None:
            error_code = str(getattr(llm_error, "error_code", error_code))
            retryable = bool(getattr(llm_error, "retryable", retryable))
        if isinstance(exc, ExternalServiceError):
            error_code = error_code if llm_error is not None else "EXTERNAL_SERVICE_ERROR"
            retryable = retryable if llm_error is not None else True
        return {
            "error_code": error_code,
            "node_name": step,
            "message": str(exc),
            "retryable": retryable,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _build_graph(self) -> object:
        try:
            from langgraph.graph import END, START, StateGraph
        except ImportError:
            logger.warning("LangGraph is not installed; using sequential fallback workflow")
            return _SequentialWorkflow(self)

        graph = StateGraph(AgentState)
        graph.add_node("analyze_requirement", self.analyze_requirement)
        graph.add_node("plan_tasks", self.plan_tasks)
        graph.add_node("retrieve_knowledge", self.retrieve_knowledge)
        graph.add_node("match_experts", self.match_experts)
        graph.add_node("generate_proposal", self.generate_proposal)

        graph.add_edge(START, "analyze_requirement")
        graph.add_edge("analyze_requirement", "plan_tasks")
        graph.add_edge("plan_tasks", "retrieve_knowledge")
        graph.add_edge("retrieve_knowledge", "match_experts")
        graph.add_edge("match_experts", "generate_proposal")
        graph.add_edge("generate_proposal", END)
        return graph.compile()


class _SequentialWorkflow:
    def __init__(self, workflow: MedicalConsultingWorkflow) -> None:
        self.workflow = workflow

    def invoke(self, state: AgentState) -> AgentState:
        current = self.workflow.analyze_requirement(state)
        current = self.workflow.plan_tasks(current)
        current = self.workflow.retrieve_knowledge(current)
        current = self.workflow.match_experts(current)
        current = self.workflow.generate_proposal(current)
        return current
