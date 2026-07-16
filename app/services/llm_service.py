from __future__ import annotations

import hashlib
import json
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

from app.config.settings import Settings, settings
from app.services.llm_client import get_llm_client
from app.utils.exceptions import ExternalServiceError
from app.utils.logger import get_logger
from app.utils.request_context import get_request_id

logger = get_logger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
NON_RETRYABLE_STATUS_CODES = {400, 401, 403, 404}


@dataclass
class LLMResponse:
    content: str
    finish_reason: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None


@dataclass
class LLMError:
    error_code: str
    message: str
    retryable: bool
    provider_status_code: int | None
    request_id: str
    attempt: int


class LLMServiceError(ExternalServiceError):
    def __init__(self, error: LLMError) -> None:
        super().__init__(error.message)
        self.error = error


class LLMService:
    """OpenAI-compatible chat client with retries, validation, and mock escape hatch."""

    def __init__(
        self,
        client: httpx.Client | None = None,
        config: Settings = settings,
        sleep_func: Callable[[float], None] = time.sleep,
    ) -> None:
        self.client = client
        self.config = config
        self.sleep = sleep_func
        self.mock_mode = config.llm_mock_mode or not config.llm_api_key

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel] | None = None,
        agent_name: str = "unknown",
    ) -> dict[str, Any] | None:
        if self.mock_mode:
            self._log_mock_call(agent_name=agent_name, output_type="json")
            return None

        response = self._chat(system_prompt, user_prompt, agent_name=agent_name)
        payload = self._parse_json_content(response.content, agent_name=agent_name)
        if schema_model is None:
            return payload
        try:
            return schema_model.model_validate(payload).model_dump()
        except ValidationError as exc:
            raise self._error(
                "LLM_SCHEMA_VALIDATION_ERROR",
                "LLM JSON response failed schema validation",
                retryable=False,
                attempt=1,
            ) from exc

    def chat_text(
        self,
        system_prompt: str,
        user_prompt: str,
        agent_name: str = "unknown",
        min_chars: int | None = None,
        citation_count: int | None = None,
    ) -> str | None:
        if self.mock_mode:
            self._log_mock_call(agent_name=agent_name, output_type="text")
            return None

        response = self._chat(system_prompt, user_prompt, agent_name=agent_name)
        text = response.content.strip()
        minimum = min_chars if min_chars is not None else self.config.llm_min_proposal_chars
        if not text:
            raise self._error(
                "LLM_INVALID_RESPONSE",
                "LLM text response was empty",
                retryable=False,
                attempt=1,
            )
        if len(text) < minimum:
            raise self._error(
                "LLM_INVALID_RESPONSE",
                "LLM text response was shorter than the minimum accepted length",
                retryable=False,
                attempt=1,
            )
        if response.finish_reason == "length":
            raise self._error(
                "LLM_INVALID_RESPONSE",
                "LLM text response appears truncated",
                retryable=False,
                attempt=1,
            )
        logger.info(
            "llm_text_validated",
            extra={
                "event": "llm_text_validated",
                "agent_name": agent_name,
                "citation_count": citation_count,
                "response_chars": len(text),
            },
        )
        return text

    def _chat(self, system_prompt: str, user_prompt: str, agent_name: str) -> LLMResponse:
        client = self.client or get_llm_client()
        if client is None:
            raise self._error(
                "LLM_CONNECTION_ERROR",
                "LLM HTTP client is not initialized",
                retryable=True,
                attempt=1,
            )

        started_at = time.monotonic()
        last_error: LLMServiceError | None = None
        max_attempts = self.config.llm_max_retries + 1
        for attempt in range(1, max_attempts + 1):
            try:
                response = self._post_chat(client, system_prompt, user_prompt, agent_name, attempt)
                self._log_attempt(
                    agent_name=agent_name,
                    attempt=attempt,
                    status="success",
                    started_at=started_at,
                    response=response,
                )
                return response
            except LLMServiceError as exc:
                last_error = exc
                self._log_attempt(
                    agent_name=agent_name,
                    attempt=attempt,
                    status="error",
                    started_at=started_at,
                    error=exc.error,
                )
                if not exc.error.retryable or attempt >= max_attempts:
                    raise
                delay = self._retry_delay(attempt, exc.error.provider_status_code)
                if time.monotonic() - started_at + delay > self.config.llm_total_timeout:
                    raise self._error(
                        "LLM_TIMEOUT",
                        "LLM total timeout exceeded",
                        retryable=True,
                        provider_status_code=exc.error.provider_status_code,
                        attempt=attempt,
                    ) from exc
                self.sleep(delay)

        if last_error is not None:
            raise last_error
        raise self._error("LLM_INVALID_RESPONSE", "LLM call failed", retryable=False, attempt=1)

    def _post_chat(
        self,
        client: httpx.Client,
        system_prompt: str,
        user_prompt: str,
        agent_name: str,
        attempt: int,
    ) -> LLMResponse:
        safe_user_prompt = self._limit_user_prompt(user_prompt)
        try:
            response = client.post(
                self.config.llm_base_url.rstrip("/") + "/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.config.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.config.llm_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": safe_user_prompt},
                    ],
                    "temperature": 0.2,
                },
            )
        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout) as exc:
            raise self._error("LLM_TIMEOUT", "LLM request timed out", True, attempt=attempt) from exc
        except (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            raise self._error("LLM_CONNECTION_ERROR", "LLM connection failed", True, attempt=attempt) from exc

        if response.status_code >= 400:
            raise self._http_error(response, attempt)

        try:
            data = response.json()
            choice = data["choices"][0]
            content = str(choice["message"]["content"])
            usage = data.get("usage") or {}
            return LLMResponse(
                content=content,
                finish_reason=choice.get("finish_reason"),
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise self._error(
                "LLM_INVALID_RESPONSE",
                "LLM response did not match OpenAI-compatible format",
                retryable=False,
                attempt=attempt,
            ) from exc

    def _http_error(self, response: httpx.Response, attempt: int) -> LLMServiceError:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                self._last_retry_after = float(retry_after)
            except ValueError:
                self._last_retry_after = None
        if response.status_code == 429:
            return self._error("LLM_RATE_LIMITED", "LLM rate limited", True, response.status_code, attempt)
        if response.status_code in {401, 403}:
            return self._error("LLM_AUTH_ERROR", "LLM authentication failed", False, response.status_code, attempt)
        if response.status_code == 400:
            return self._error("LLM_BAD_REQUEST", "LLM request was rejected", False, response.status_code, attempt)
        if response.status_code in RETRYABLE_STATUS_CODES:
            return self._error("LLM_SERVER_ERROR", "LLM provider server error", True, response.status_code, attempt)
        retryable = response.status_code not in NON_RETRYABLE_STATUS_CODES
        return self._error("LLM_INVALID_RESPONSE", "LLM provider returned an error", retryable, response.status_code, attempt)

    def _parse_json_content(self, content: str, agent_name: str) -> dict[str, Any]:
        candidates = [content]
        repaired = self._extract_json_candidate(content)
        if repaired != content:
            candidates.append(repaired)
        for candidate in candidates[:2]:
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
        logger.info(
            "llm_json_parse_failed",
            extra={"event": "llm_json_parse_failed", "agent_name": agent_name},
        )
        raise self._error(
            "LLM_JSON_PARSE_ERROR",
            "LLM did not return valid JSON",
            retryable=False,
            attempt=1,
        )

    def _extract_json_candidate(self, content: str) -> str:
        stripped = content.strip()
        fenced = re.search(r"```(?:json)?\s*(.*?)```", stripped, re.DOTALL | re.IGNORECASE)
        if fenced:
            return fenced.group(1).strip()
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start >= 0 and end > start:
            return stripped[start : end + 1]
        return stripped

    def _retry_delay(self, attempt: int, status_code: int | None) -> float:
        retry_after = getattr(self, "_last_retry_after", None)
        if retry_after is not None:
            self._last_retry_after = None
            return min(float(retry_after), self.config.llm_retry_max_delay)
        base = self.config.llm_retry_base_delay * (2 ** (attempt - 1))
        jitter = random.uniform(0, max(self.config.llm_retry_base_delay, 0.001))
        return min(base + jitter, self.config.llm_retry_max_delay)

    def _error(
        self,
        error_code: str,
        message: str,
        retryable: bool,
        provider_status_code: int | None = None,
        attempt: int = 1,
    ) -> LLMServiceError:
        return LLMServiceError(
            LLMError(
                error_code=error_code,
                message=message,
                retryable=retryable,
                provider_status_code=provider_status_code,
                request_id=get_request_id(),
                attempt=attempt,
            )
        )

    def _log_attempt(
        self,
        agent_name: str,
        attempt: int,
        status: str,
        started_at: float,
        response: LLMResponse | None = None,
        error: LLMError | None = None,
    ) -> None:
        logger.info(
            "llm_call_attempt",
            extra={
                "event": "llm_call_attempt",
                "workflow_id": get_request_id(),
                "agent_name": agent_name,
                "model": self.config.llm_model,
                "provider_host": urlparse(self.config.llm_base_url).netloc,
                "attempt": attempt,
                "status": status,
                "duration_ms": round((time.monotonic() - started_at) * 1000, 2),
                "prompt_tokens": response.prompt_tokens if response else None,
                "completion_tokens": response.completion_tokens if response else None,
                "total_tokens": response.total_tokens if response else None,
                "error_code": error.error_code if error else None,
                "provider_status_code": error.provider_status_code if error else None,
                "mock": False,
            },
        )

    def _log_mock_call(self, agent_name: str, output_type: str) -> None:
        logger.info(
            "llm_mock_mode_used",
            extra={
                "event": "llm_mock_mode_used",
                "workflow_id": get_request_id(),
                "agent_name": agent_name,
                "model": self.config.llm_model,
                "provider_host": urlparse(self.config.llm_base_url).netloc,
                "attempt": 0,
                "status": "mock",
                "mock": True,
                "output_type": output_type,
            },
        )

    def _limit_user_prompt(self, user_prompt: str) -> str:
        if len(user_prompt) <= self.config.llm_max_input_chars:
            return user_prompt
        digest = hashlib.sha256(user_prompt.encode("utf-8")).hexdigest()[:12]
        logger.info(
            "llm_user_prompt_truncated",
            extra={
                "event": "llm_user_prompt_truncated",
                "prompt_chars": len(user_prompt),
                "prompt_hash": digest,
            },
        )
        return user_prompt[: self.config.llm_max_input_chars]
