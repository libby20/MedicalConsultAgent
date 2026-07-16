from __future__ import annotations

import pickle
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config.settings import settings
from app.services.document_service import DocumentService
from app.utils.logger import get_logger

logger = get_logger(__name__)


class LocalVectorIndex:
    def __init__(self, vector_store_path: str | Path | None = None) -> None:
        self.vector_store_path = Path(vector_store_path or settings.vector_store_path)
        self.index_file = self.vector_store_path / "tfidf_index.pkl"

    def build(self, knowledge_dir: str | Path = "data/knowledge") -> None:
        self.vector_store_path.mkdir(parents=True, exist_ok=True)
        document_service = DocumentService(knowledge_dir)
        chunks = document_service.split_documents(document_service.load_documents())
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        matrix = vectorizer.fit_transform([chunk["content"] for chunk in chunks])
        with self.index_file.open("wb") as file:
            pickle.dump({"vectorizer": vectorizer, "matrix": matrix, "chunks": chunks}, file)
        logger.info("Built local vector index at %s", self.index_file)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, object]]:
        if not self.index_file.exists():
            logger.info("Vector index missing; building local index")
            self.build()
        with self.index_file.open("rb") as file:
            payload = pickle.load(file)

        vectorizer: TfidfVectorizer = payload["vectorizer"]
        matrix = payload["matrix"]
        chunks: list[dict[str, str]] = payload["chunks"]
        query_vector = vectorizer.transform([query])
        scores = cosine_similarity(query_vector, matrix)[0]
        ranked_indexes = scores.argsort()[::-1][:top_k]
        return [
            {
                "content": chunks[index]["content"],
                "source": chunks[index]["source"],
                "score": round(float(scores[index]), 4),
            }
            for index in ranked_indexes
            if float(scores[index]) > 0
        ]
