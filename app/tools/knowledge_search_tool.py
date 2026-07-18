from __future__ import annotations

from app.config.settings import settings
from app.models.rag import RetrievalQuery, RetrievalResponse, Retriever
from app.services.retriever_factory import get_retriever


class KnowledgeSearchTool:
    def __init__(self, retriever: Retriever | None = None) -> None:
        self.retriever = retriever or get_retriever()

    def search(self, query: str, top_k: int = 5) -> list[dict[str, object]]:
        response = self.search_response(query=query, top_k=top_k)
        return [evidence.to_legacy_dict() for evidence in response.evidences]

    def search_response(
        self,
        query: str,
        top_k: int = 5,
        disease_area: str | None = None,
        project_type: str | None = None,
        document_types: list[str] | None = None,
        access_levels: list[str] | None = None,
        min_score: float | None = None,
    ) -> RetrievalResponse:
        return self.retriever.search(
            RetrievalQuery(
                query=query,
                top_k=top_k or settings.rag_top_k,
                min_score=min_score,
                disease_area=disease_area,
                project_type=project_type,
                document_types=document_types or [],
                access_levels=access_levels or ["internal"],
            )
        )
