from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.models.database import init_db
from app.services.embedding_service import LocalVectorIndex
from app.services.retriever_factory import close_retriever
from scripts.seed_experts import seed_experts


@pytest.fixture(scope="session", autouse=True)
def prepare_demo_data() -> None:
    init_db()
    seed_experts(replace=True)
    LocalVectorIndex().build()


@pytest.fixture(autouse=True)
def reset_retriever_state():
    close_retriever()
    yield
    close_retriever()
