from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Requirement(BaseModel):
    client_type: str = ""
    disease_area: str = ""
    project_type: str = ""
    research_topics: list[str] = Field(default_factory=list)
    target_market: str = ""
    expert_requirements: list[str] = Field(default_factory=list)
    risk_tags: list[str] = Field(default_factory=list)
    classification: dict[str, Any] = Field(default_factory=dict)


class PlanTask(BaseModel):
    task_id: str
    task_type: str
    description: str


class KnowledgeChunk(BaseModel):
    content: str
    source: str
    score: float


class ExpertMatch(BaseModel):
    id: int
    name: str
    hospital: str
    department: str
    city: str
    score: float
    rating: float
    availability: bool
    match_reasons: list[str]


class AgentRunRequest(BaseModel):
    query: str = Field(min_length=5)


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2)
    top_k: int = Field(default=5, ge=1, le=20)
    min_score: float | None = Field(default=None, ge=0, le=1)
    disease_area: str | None = None
    project_type: str | None = None
    document_types: list[str] = Field(default_factory=list)
    access_levels: list[str] = Field(default_factory=lambda: ["internal"])


class ExpertMatchRequest(BaseModel):
    disease_area: str = Field(min_length=1)
    department: str | None = None
    city: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class AgentRunResponse(BaseModel):
    request_id: str
    requirement: dict[str, Any]
    plan: list[dict[str, Any]]
    knowledge_results: list[dict[str, Any]]
    retrieval_responses: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_no_answer: bool = False
    expert_results: list[dict[str, Any]]
    proposal: str
    status: Literal["pending", "running", "completed", "partial_success", "failed"]
    errors: list[dict[str, Any]] = Field(default_factory=list)
