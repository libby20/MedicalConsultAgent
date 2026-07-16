from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import unquote

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


AppEnv = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Medical Consulting Agent Platform"
    app_version: str = "0.1.0"
    app_env: AppEnv = "development"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_mock_mode: bool = True
    llm_connect_timeout: float = Field(default=5.0, gt=0)
    llm_read_timeout: float = Field(default=60.0, gt=0)
    llm_write_timeout: float = Field(default=10.0, gt=0)
    llm_pool_timeout: float = Field(default=5.0, gt=0)
    llm_total_timeout: float = Field(default=90.0, gt=0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_retry_base_delay: float = Field(default=0.5, ge=0)
    llm_retry_max_delay: float = Field(default=5.0, ge=0)
    llm_max_input_chars: int = Field(default=12000, ge=100)
    llm_min_proposal_chars: int = Field(default=200, ge=1)
    llm_log_prompt_content: bool = False
    llm_log_response_content: bool = False
    embedding_model: str = "local-tfidf"
    database_url: str = "sqlite:///./data/app.db"
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=20, ge=0)
    db_pool_timeout: int = Field(default=30, ge=1)
    db_pool_recycle: int = Field(default=1800, ge=1)
    db_pool_pre_ping: bool = True
    db_echo: bool = False
    vector_store_path: str = "./data/vector_store"
    top_k: int = Field(default=5, ge=1, le=20)
    api_base_url: str = "http://localhost:8000"

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.app_env != "production":
            return self

        if self.database_url.startswith("sqlite"):
            raise ValueError("production environment must not use SQLite DATABASE_URL")
        if not self.llm_api_key.strip():
            raise ValueError("production environment requires LLM_API_KEY")
        if self.llm_mock_mode:
            raise ValueError("production environment must not enable LLM_MOCK_MODE")
        if self.llm_total_timeout <= self.llm_connect_timeout:
            raise ValueError("LLM_TOTAL_TIMEOUT must be greater than LLM_CONNECT_TIMEOUT")
        return self

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def database_dialect(self) -> str:
        return make_url(self.database_url).get_backend_name()

    @property
    def is_sqlite(self) -> bool:
        return self.database_dialect == "sqlite"

    @property
    def sanitized_database_info(self) -> dict[str, str | int | None]:
        url = make_url(self.database_url)
        database = url.database or ""
        if self.is_sqlite:
            return {
                "dialect": url.get_backend_name(),
                "driver": url.get_driver_name(),
                "host": None,
                "port": None,
                "database": database,
            }
        return {
            "dialect": url.get_backend_name(),
            "driver": url.get_driver_name(),
            "host": url.host,
            "port": url.port,
            "database": unquote(database),
        }


settings = Settings()
