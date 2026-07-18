from __future__ import annotations

from typing import Any

from app.config.settings import settings
from app.tools.knowledge_search_tool import KnowledgeSearchTool


class KnowledgeAgent:
    def __init__(self, search_tool: KnowledgeSearchTool | None = None) -> None:
        self.search_tool = search_tool or KnowledgeSearchTool()

    def retrieve(self, requirement: dict[str, Any], plan: list[dict[str, Any]]) -> dict[str, Any]:
        queries = self._build_queries(requirement, plan)
        seen: set[tuple[str, str]] = set()
        results: list[dict[str, object]] = []
        retrieval_responses: list[dict[str, Any]] = []
        for query in queries:
            response = self.search_tool.search_response(
                query,
                top_k=settings.rag_top_k,
                disease_area=str(requirement.get("disease_area") or "") or None,
            )
            retrieval_responses.append(response.model_dump(mode="json"))
            for evidence in response.evidences:
                item = evidence.to_legacy_dict()
                key = (str(item["chunk_id"]), str(item["checksum"]))
                if key in seen:
                    continue
                seen.add(key)
                enriched = dict(item)
                enriched["query"] = query
                results.append(enriched)
        no_answer = bool(retrieval_responses) and not results
        return {
            "retrieval_queries": queries,
            "knowledge_results": results[: settings.rag_top_k * 2],
            "retrieval_responses": retrieval_responses,
            "knowledge_no_answer": no_answer,
        }

    def _build_queries(
        self, requirement: dict[str, Any], plan: list[dict[str, Any]]
    ) -> list[str]:
        disease_area = requirement.get("disease_area", "")
        topics = requirement.get("research_topics") or []
        queries = [f"{disease_area} {topic}" for topic in topics]
        queries.extend(
            task["description"]
            for task in plan
            if task.get("task_type") == "knowledge_retrieval"
        )
        return [query.strip() for query in queries if query.strip()]
