from __future__ import annotations

import pytest

from app.config.settings import settings
from app.models.database import init_db
from app.utils.exceptions import DatabaseServiceError


def test_production_refuses_metadata_create_all(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")

    with pytest.raises(DatabaseServiceError, match="Alembic"):
        init_db()
