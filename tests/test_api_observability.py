from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_root_returns_service_metadata() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.json()["name"] == "Medical Consulting Agent Platform"
    assert response.json()["version"] == "0.1.0"
    assert response.json()["docs_url"] == "/docs"
    assert response.headers["X-Request-ID"]


def test_live_and_ready_health_checks() -> None:
    client = TestClient(app)

    live = client.get("/health/live")
    ready = client.get("/health/ready")

    assert live.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["checks"]["initialized"] is True


def test_agent_run_uses_request_id_from_header() -> None:
    response = TestClient(app).post(
        "/api/v1/agent/run",
        headers={"X-Request-ID": "test-request-id"},
        json={
            "query": "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。"
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-request-id"
    assert body["request_id"] == "test-request-id"
    assert body["status"] == "completed"
    assert body["errors"] == []
