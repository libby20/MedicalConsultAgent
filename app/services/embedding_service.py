from __future__ import annotations

import hashlib
import math
import random
import time
from enum import Enum
from pathlib import Path
from typing import Protocol

import httpx

from app.config.settings import settings
from app.models.rag import RetrievalQuery
from app.services.retrievers import TfidfRetriever
from app.utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingErrorCode(str, Enum):
    CONNECTION_ERROR = "EMBEDDING_CONNECTION_ERROR"
    TIMEOUT = "EMBEDDING_TIMEOUT"
    RATE_LIMITED = "EMBEDDING_RATE_LIMITED"
    AUTH_ERROR = "EMBEDDING_AUTH_ERROR"
    BAD_REQUEST = "EMBEDDING_BAD_REQUEST"
    SERVER_ERROR = "EMBEDDING_SERVER_ERROR"
    INVALID_RESPONSE = "EMBEDDING_INVALID_RESPONSE"
    DIMENSION_MISMATCH = "EMBEDDING_DIMENSION_MISMATCH"


class EmbeddingServiceError(Exception):
    def __init__(
        self,
        error_code: EmbeddingErrorCode,
        message: str,
        *,
        retryable: bool = False,
        provider_status_code: int | None = None,
        attempt: int = 0,
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.retryable = retryable
        self.provider_status_code = provider_status_code
        self.attempt = attempt


class EmbeddingProvider(Protocol):
    @property
    def dimension(self) -> int:
        ...

    @property
    def model_name(self) -> str:
        ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...

    def health_check(self) -> bool:
        ...

    def close(self) -> None:
        ...


class DeterministicMockEmbeddingProvider:
    def __init__(self, dimension: int | None = None, model_name: str | None = None) -> None:
        self._dimension = dimension or settings.embedding_dimension
        self._model_name = model_name or settings.embedding_model

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def health_check(self) -> bool:
        return self.dimension > 0

    def close(self) -> None:
        return None

    def _embed(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = []
        for index in range(self.dimension):
            byte = digest[index % len(digest)]
            values.append((byte / 127.5) - 1.0)
        return normalize_vector(values, self.dimension)


class OpenAICompatibleEmbeddingProvider:
    def __init__(self, client: httpx.Client | None = None) -> None:
        timeout = httpx.Timeout(
            connect=settings.embedding_connect_timeout,
            read=settings.embedding_read_timeout,
            write=settings.embedding_write_timeout,
            pool=settings.embedding_pool_timeout,
        )
        self.client = client or httpx.Client(timeout=timeout)
        self._owns_client = client is None

    @property
    def dimension(self) -> int:
        return settings.embedding_dimension

    @property
    def model_name(self) -> str:
        return settings.embedding_model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), settings.embedding_batch_size):
            batch = texts[start : start + settings.embedding_batch_size]
            vectors.extend(self._embed_batch(batch))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed_batch([text])[0]

    def health_check(self) -> bool:
        return bool(settings.embedding_api_key.strip())

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        started = time.perf_counter()
        deadline = started + settings.embedding_total_timeout
        last_error: EmbeddingServiceError | None = None
        for attempt in range(1, settings.embedding_max_retries + 2):
            try:
                response = self.client.post(
                    f"{settings.embedding_base_url.rstrip('/')}/embeddings",
                    headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                    json={"model": settings.embedding_model, "input": texts},
                )
                if response.status_code >= 400:
                    raise self._http_error(response, attempt)
                data = response.json()
                vectors = [item.get("embedding") for item in data.get("data", [])]
                if len(vectors) != len(texts):
                    raise EmbeddingServiceError(
                        EmbeddingErrorCode.INVALID_RESPONSE,
                        "Embedding response count does not match input batch size.",
                        attempt=attempt,
                    )
                normalized = [normalize_vector(vector, self.dimension) for vector in vectors]
                usage = data.get("usage") or {}
                logger.info(
                    "embedding_request_completed",
                    extra={
                        "event": "embedding_request_completed",
                        "status": "success",
                        "model": settings.embedding_model,
                        "duration_ms": int((time.perf_counter() - started) * 1000),
                        "batch_size": len(texts),
                        "prompt_chars": sum(len(text) for text in texts),
                        "total_tokens": usage.get("total_tokens"),
                    },
                )
                return normalized
            except EmbeddingServiceError as exc:
                last_error = exc
                if not exc.retryable or attempt > settings.embedding_max_retries or time.perf_counter() >= deadline:
                    raise exc
                self._sleep_before_retry(attempt, deadline, retry_after=getattr(exc, "retry_after", None))
            except (httpx.ConnectError, httpx.RemoteProtocolError) as exc:
                last_error = EmbeddingServiceError(
                    EmbeddingErrorCode.CONNECTION_ERROR,
                    "Embedding provider connection failed.",
                    retryable=True,
                    attempt=attempt,
                )
                if attempt > settings.embedding_max_retries or time.perf_counter() >= deadline:
                    raise last_error from exc
                self._sleep_before_retry(attempt, deadline, retry_after=None)
            except (httpx.TimeoutException, httpx.PoolTimeout) as exc:
                last_error = EmbeddingServiceError(
                    EmbeddingErrorCode.TIMEOUT,
                    "Embedding provider request timed out.",
                    retryable=True,
                    attempt=attempt,
                )
                if attempt > settings.embedding_max_retries or time.perf_counter() >= deadline:
                    raise last_error from exc
                self._sleep_before_retry(attempt, deadline, retry_after=None)
        assert last_error is not None
        raise last_error

    def _http_error(self, response: httpx.Response, attempt: int) -> EmbeddingServiceError:
        status = response.status_code
        retry_after = response.headers.get("Retry-After")
        if status == 429:
            error = EmbeddingServiceError(
                EmbeddingErrorCode.RATE_LIMITED,
                "Embedding provider rate limited the request.",
                retryable=True,
                provider_status_code=status,
                attempt=attempt,
            )
            error.retry_after = retry_after  # type: ignore[attr-defined]
            return error
        if status in {500, 502, 503, 504}:
            return EmbeddingServiceError(
                EmbeddingErrorCode.SERVER_ERROR,
                "Embedding provider server error.",
                retryable=True,
                provider_status_code=status,
                attempt=attempt,
            )
        if status in {401, 403}:
            return EmbeddingServiceError(
                EmbeddingErrorCode.AUTH_ERROR,
                "Embedding provider authentication failed.",
                provider_status_code=status,
                attempt=attempt,
            )
        if status == 400:
            return EmbeddingServiceError(
                EmbeddingErrorCode.BAD_REQUEST,
                "Embedding provider rejected the request.",
                provider_status_code=status,
                attempt=attempt,
            )
        return EmbeddingServiceError(
            EmbeddingErrorCode.INVALID_RESPONSE,
            "Embedding provider returned an unsupported error response.",
            provider_status_code=status,
            attempt=attempt,
        )

    def _sleep_before_retry(self, attempt: int, deadline: float, retry_after: str | None = None) -> None:
        delay = min(settings.embedding_retry_base_delay * (2 ** (attempt - 1)), settings.embedding_retry_max_delay)
        if retry_after:
            try:
                delay = min(float(retry_after), settings.embedding_retry_max_delay)
            except ValueError:
                pass
        delay += random.uniform(0, min(delay * 0.1, 0.25))
        time.sleep(max(0, min(delay, deadline - time.perf_counter())))


def create_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "mock":
        return DeterministicMockEmbeddingProvider()
    return OpenAICompatibleEmbeddingProvider()


def normalize_vector(vector: object, expected_dimension: int) -> list[float]:
    if not isinstance(vector, list) or len(vector) != expected_dimension:
        raise EmbeddingServiceError(
            EmbeddingErrorCode.DIMENSION_MISMATCH,
            "Embedding vector dimension does not match configuration.",
        )
    normalized = [float(value) for value in vector]
    if any(math.isnan(value) or math.isinf(value) for value in normalized):
        raise EmbeddingServiceError(
            EmbeddingErrorCode.INVALID_RESPONSE,
            "Embedding vector contains NaN or Infinity.",
        )
    norm = math.sqrt(sum(value * value for value in normalized))
    if norm == 0:
        raise EmbeddingServiceError(EmbeddingErrorCode.INVALID_RESPONSE, "Embedding vector is empty.")
    return [value / norm for value in normalized]


class LocalVectorIndex:
    """Backward-compatible wrapper around the unified TF-IDF retriever."""

    def __init__(self, vector_store_path: str | Path | None = None) -> None:
        self.retriever = TfidfRetriever(index_path=vector_store_path or settings.rag_index_path)
        self.vector_store_path = self.retriever.index_path
        self.index_file = self.retriever.index_file

    def build(self, knowledge_dir: str | Path | None = None) -> None:
        if knowledge_dir is not None:
            self.retriever = TfidfRetriever(index_path=self.vector_store_path, knowledge_path=knowledge_dir)
        result = self.retriever.build_from_documents()
        if not result.success:
            message = result.errors[0].message if result.errors else "Failed to build local vector index."
            raise RuntimeError(message)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, object]]:
        response = self.retriever.search(RetrievalQuery(query=query, top_k=top_k or settings.rag_top_k))
        return [evidence.to_legacy_dict() for evidence in response.evidences]
