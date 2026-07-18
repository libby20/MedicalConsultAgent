from __future__ import annotations

from typing import Any, Literal, TypedDict


WorkflowStatus = Literal["pending", "running", "completed", "partial_success", "failed"]


class WorkflowError(TypedDict):
    error_code: str
    node_name: str
    message: str
    retryable: bool
    timestamp: str


class AgentState(TypedDict, total=False):
    request_id: str
    user_query: str
    requirement: dict[str, Any]
    plan: list[dict[str, Any]]
    retrieval_queries: list[str]
    knowledge_results: list[dict[str, Any]]
    retrieval_responses: list[dict[str, Any]]
    knowledge_no_answer: bool
    expert_results: list[dict[str, Any]]
    proposal: str
    current_step: str
    status: WorkflowStatus
    errors: list[WorkflowError]
