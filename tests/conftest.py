from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.models.database import get_session, init_db
from app.repositories.expert_repository import ExpertRepository
from app.services.embedding_service import LocalVectorIndex
from scripts.init_database import EXPERTS


@pytest.fixture(scope="session", autouse=True)
def prepare_demo_data() -> None:
    init_db()
    with get_session() as session:
        ExpertRepository(session).replace_all(EXPERTS)
    LocalVectorIndex().build()
