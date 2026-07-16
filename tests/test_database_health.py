from __future__ import annotations

from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app


def test_ready_health_checks_database_success() -> None:
    response = TestClient(app).get("/health/ready")

    assert response.status_code == 200
    assert response.json()["checks"]["database"] is True


def test_ready_health_reports_database_failure(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "check_database_connection", lambda: False)

    response = TestClient(app).get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "unready"
    assert response.json()["checks"]["database"] is False


def test_live_health_does_not_depend_on_database(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "check_database_connection", lambda: False)

    response = TestClient(app).get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
