from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.config.settings import settings
from app.models.database import Expert, get_session
from scripts.seed_experts import EXPERTS, seed_experts


def _expert_count() -> int:
    with get_session() as session:
        return int(session.scalar(select(func.count()).select_from(Expert)) or 0)


def test_seed_experts_is_idempotent() -> None:
    seed_experts(replace=True)
    first_count = _expert_count()
    first_result = seed_experts()
    second_result = seed_experts()
    second_count = _expert_count()

    assert first_count == len(EXPERTS)
    assert second_count == first_count
    assert first_result["inserted"] == 0
    assert second_result["inserted"] == 0
    assert second_result["updated"] == len(EXPERTS)


def test_seed_replace_is_blocked_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")

    with pytest.raises(RuntimeError, match="Refusing to replace"):
        seed_experts(replace=True)
