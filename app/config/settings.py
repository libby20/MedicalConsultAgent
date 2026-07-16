from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    embedding_model: str = "local-tfidf"
    database_url: str = "sqlite:///./data/app.db"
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


settings = Settings()
