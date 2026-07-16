from __future__ import annotations

from app.services.llm_service import LLMService


def test_mock_mode_does_not_call_external_api() -> None:
    service = LLMService()

    assert service.mock_mode is True
    assert service.chat_json("system", "user") is None
    assert service.chat_text("system", "user") is None
