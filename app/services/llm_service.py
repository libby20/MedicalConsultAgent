from __future__ import annotations

import json
from typing import Any

import requests

from app.config.settings import settings
from app.utils.exceptions import ExternalServiceError


class LLMService:
    """OpenAI-compatible chat client with a hard mock-mode escape hatch."""

    def __init__(self) -> None:
        self.mock_mode = settings.llm_mock_mode or not settings.llm_api_key

    def chat_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        if self.mock_mode:
            return None

        content = self._chat(system_prompt, user_prompt)
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ExternalServiceError("LLM did not return valid JSON") from exc

    def chat_text(self, system_prompt: str, user_prompt: str) -> str | None:
        if self.mock_mode:
            return None
        return self._chat(system_prompt, user_prompt)

    def _chat(self, system_prompt: str, user_prompt: str) -> str:
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.llm_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.llm_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
            },
            timeout=60,
        )
        if response.status_code >= 400:
            raise ExternalServiceError(f"LLM request failed: {response.status_code}")
        data = response.json()
        return str(data["choices"][0]["message"]["content"])
