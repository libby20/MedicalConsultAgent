from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest

from app.config.settings import Settings
from app.models.schemas import Requirement
from app.services.llm_service import LLMService, LLMServiceError
from app.utils.request_context import reset_request_id, set_request_id


def _settings(**overrides: Any) -> Settings:
    values = {
        "app_env": "test",
        "llm_mock_mode": False,
        "llm_api_key": "test-secret-key",
        "llm_base_url": "https://llm.example/v1",
        "llm_model": "test-model",
        "llm_max_retries": 2,
        "llm_retry_base_delay": 0,
        "llm_retry_max_delay": 5,
        "llm_total_timeout": 90,
        "llm_min_proposal_chars": 20,
    }
    values.update(overrides)
    return Settings(**values)


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _chat_response(content: str, status_code: int = 200, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers=headers,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 8},
        },
    )


def test_normal_llm_json_response_validates_schema() -> None:
    service = LLMService(
        client=_client(
            lambda _: _chat_response(
                '{"client_type":"药企","disease_area":"肺癌","project_type":"市场研究","research_topics":["竞品分析"],"target_market":"中国","expert_requirements":["肿瘤内科"],"risk_tags":[]}'
            )
        ),
        config=_settings(),
        sleep_func=lambda _: None,
    )

    result = service.chat_json("system", "user", schema_model=Requirement, agent_name="RequirementAgent")

    assert result is not None
    assert result["disease_area"] == "肺癌"
    assert result["research_topics"] == ["竞品分析"]


def test_mock_mode_does_not_call_transport_and_agent_schema_can_validate() -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return _chat_response("{}")

    service = LLMService(client=_client(handler), config=_settings(llm_mock_mode=True))

    assert service.chat_json("system", "user", schema_model=Requirement, agent_name="RequirementAgent") is None
    assert called is False


@pytest.mark.parametrize(
    ("exception", "expected_code"),
    [
        (httpx.ConnectTimeout("connect timeout"), "LLM_TIMEOUT"),
        (httpx.ReadTimeout("read timeout"), "LLM_TIMEOUT"),
        (httpx.ConnectError("connection failed"), "LLM_CONNECTION_ERROR"),
    ],
)
def test_retryable_network_errors_retry(exception: Exception, expected_code: str) -> None:
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise exception
        return _chat_response("A valid proposal body with enough chars.")

    service = LLMService(client=_client(handler), config=_settings(), sleep_func=lambda _: None)

    assert service.chat_text("system", "user", agent_name="ProposalAgent") is not None
    assert attempts == 3


@pytest.mark.parametrize("status_code", [429, 500])
def test_retryable_http_status_codes_retry(status_code: int) -> None:
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            return httpx.Response(status_code)
        return _chat_response("A valid proposal body with enough chars.")

    service = LLMService(client=_client(handler), config=_settings(), sleep_func=lambda _: None)

    service.chat_text("system", "user", agent_name="ProposalAgent")
    assert attempts == 2


@pytest.mark.parametrize(("status_code", "error_code"), [(400, "LLM_BAD_REQUEST"), (401, "LLM_AUTH_ERROR")])
def test_non_retryable_http_status_codes_do_not_retry(status_code: int, error_code: str) -> None:
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(status_code)

    service = LLMService(client=_client(handler), config=_settings(), sleep_func=lambda _: None)

    with pytest.raises(LLMServiceError) as exc:
        service.chat_text("system", "user", agent_name="ProposalAgent")

    assert attempts == 1
    assert exc.value.error.error_code == error_code
    assert exc.value.error.retryable is False


def test_max_retry_count_is_enforced() -> None:
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(500)

    service = LLMService(client=_client(handler), config=_settings(llm_max_retries=2), sleep_func=lambda _: None)

    with pytest.raises(LLMServiceError) as exc:
        service.chat_text("system", "user", agent_name="ProposalAgent")

    assert attempts == 3
    assert exc.value.error.error_code == "LLM_SERVER_ERROR"


def test_retry_after_header_is_respected() -> None:
    attempts = 0
    delays: list[float] = []

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return _chat_response("A valid proposal body with enough chars.")

    service = LLMService(client=_client(handler), config=_settings(), sleep_func=delays.append)

    service.chat_text("system", "user", agent_name="ProposalAgent")
    assert delays == [2.0]


def test_invalid_json_raises_parse_error() -> None:
    service = LLMService(client=_client(lambda _: _chat_response("not-json")), config=_settings())

    with pytest.raises(LLMServiceError) as exc:
        service.chat_json("system", "user", schema_model=Requirement, agent_name="RequirementAgent")

    assert exc.value.error.error_code == "LLM_JSON_PARSE_ERROR"


def test_schema_validation_failure_raises_schema_error() -> None:
    service = LLMService(client=_client(lambda _: _chat_response('{"client_type": 123}')), config=_settings())

    with pytest.raises(LLMServiceError) as exc:
        service.chat_json("system", "user", schema_model=Requirement, agent_name="RequirementAgent")

    assert exc.value.error.error_code == "LLM_SCHEMA_VALIDATION_ERROR"


@pytest.mark.parametrize("content", ["", "too short"])
def test_invalid_proposal_text_is_rejected(content: str) -> None:
    service = LLMService(client=_client(lambda _: _chat_response(content)), config=_settings(llm_min_proposal_chars=20))

    with pytest.raises(LLMServiceError) as exc:
        service.chat_text("system", "user", agent_name="ProposalAgent")

    assert exc.value.error.error_code == "LLM_INVALID_RESPONSE"


def test_log_records_request_id_and_does_not_leak_api_key() -> None:
    records: list[logging.LogRecord] = []

    class CaptureHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    from app.services import llm_service as llm_module

    handler = CaptureHandler()
    llm_module.logger.addHandler(handler)
    token = set_request_id("llm-request-id")
    try:
        service = LLMService(
            client=_client(lambda _: _chat_response("A valid proposal body with enough chars.")),
            config=_settings(),
        )
        service.chat_text("system", "user", agent_name="ProposalAgent")
    finally:
        reset_request_id(token)
        llm_module.logger.removeHandler(handler)

    attempt_records = [record for record in records if getattr(record, "event", "") == "llm_call_attempt"]
    assert attempt_records
    assert getattr(attempt_records[-1], "workflow_id") == "llm-request-id"
    assert "test-secret-key" not in str(attempt_records[-1].__dict__)
