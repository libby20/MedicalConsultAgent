from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config.settings import Settings


def test_settings_default_to_development_mock_mode() -> None:
    settings = Settings()

    assert settings.app_env == "development"
    assert settings.llm_mock_mode is True
    assert settings.is_development is True


def test_production_rejects_sqlite_database() -> None:
    with pytest.raises(ValidationError, match="must not use SQLite"):
        Settings(
            app_env="production",
            database_url="sqlite:///./data/app.db",
            llm_api_key="test-key",
            llm_mock_mode=False,
        )


def test_production_requires_llm_api_key() -> None:
    with pytest.raises(ValidationError, match="requires LLM_API_KEY"):
        Settings(
            app_env="production",
            database_url="mysql+pymysql://user:pass@localhost/app",
            llm_api_key="",
            llm_mock_mode=False,
        )


def test_production_rejects_mock_llm_mode() -> None:
    with pytest.raises(ValidationError, match="must not enable LLM_MOCK_MODE"):
        Settings(
            app_env="production",
            database_url="mysql+pymysql://user:pass@localhost/app",
            llm_api_key="test-key",
            llm_mock_mode=True,
        )


def test_database_info_is_sanitized() -> None:
    settings = Settings(
        database_url="mysql+pymysql://username:secret@mysql-host:3306/medical_agent?charset=utf8mb4"
    )

    assert settings.sanitized_database_info == {
        "dialect": "mysql",
        "driver": "pymysql",
        "host": "mysql-host",
        "port": 3306,
        "database": "medical_agent",
    }
    assert "secret" not in str(settings.sanitized_database_info)
