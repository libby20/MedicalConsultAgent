from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.llm_client import get_llm_client


def test_llm_client_lifespan_initializes_and_closes_client() -> None:
    assert get_llm_client() is None

    with TestClient(app):
        client = get_llm_client()
        assert client is not None
        assert client.is_closed is False

    assert get_llm_client() is None
