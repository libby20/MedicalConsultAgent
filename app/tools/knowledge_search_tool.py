from __future__ import annotations

from app.config.settings import settings
from app.services.embedding_service import LocalVectorIndex


class KnowledgeSearchTool:
    def __init__(self, vector_index: LocalVectorIndex | None = None) -> None:
        self.vector_index = vector_index or LocalVectorIndex()

    def search(self, query: str, top_k: int = 5) -> list[dict[str, object]]:
        return self.vector_index.search(query=query, top_k=top_k or settings.top_k)
