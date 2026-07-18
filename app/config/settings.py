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
    embedding_provider: Literal["mock", "openai_compatible"] = "mock"
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "mock-embedding-v1"
    embedding_dimension: int = Field(default=384, gt=0)
    embedding_batch_size: int = Field(default=32, ge=1, le=512)
    embedding_connect_timeout: float = Field(default=5.0, gt=0)
    embedding_read_timeout: float = Field(default=60.0, gt=0)
    embedding_write_timeout: float = Field(default=20.0, gt=0)
    embedding_pool_timeout: float = Field(default=5.0, gt=0)
    embedding_total_timeout: float = Field(default=120.0, gt=0)
    embedding_max_retries: int = Field(default=2, ge=0, le=5)
    embedding_retry_base_delay: float = Field(default=0.5, ge=0)
    embedding_retry_max_delay: float = Field(default=5.0, ge=0)
    database_url: str = "sqlite:///./data/app.db"
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=20, ge=0)
    db_pool_timeout: int = Field(default=30, ge=1)
    db_pool_recycle: int = Field(default=1800, ge=1)
    db_pool_pre_ping: bool = True
    db_echo: bool = False
    vector_store_path: str = "./data/vector_store"
    top_k: int = Field(default=5, ge=1, le=20)
    rag_retriever_type: Literal["tfidf", "milvus"] = "tfidf"
    rag_knowledge_path: str = "./data/knowledge"
    rag_index_path: str = "./data/vector_store"
    rag_top_k: int = Field(default=5, ge=1, le=50)
    rag_min_score: float = Field(default=0.15, ge=0, le=1)
    rag_min_evidence_count: int = Field(default=1, ge=0)
    rag_chunk_size: int = Field(default=800, ge=100)
    rag_chunk_overlap: int = Field(default=120, ge=0)
    rag_min_chunk_chars: int = Field(default=80, ge=1)
    rag_allow_auto_build: bool = False
    rag_fail_on_stale_index: bool = True
    milvus_host: str = "localhost"
    milvus_port: int = Field(default=19530, ge=1, le=65535)
    milvus_user: str = ""
    milvus_password: str = ""
    milvus_database: str = "default"
    milvus_collection: str = "medical_knowledge_chunks"
    milvus_alias: str = "default"
    milvus_connect_timeout: float = Field(default=5.0, gt=0)
    milvus_metric_type: Literal["COSINE", "IP", "L2"] = "COSINE"
    milvus_index_type: Literal["HNSW", "IVF_FLAT", "AUTOINDEX"] = "HNSW"
    milvus_hnsw_m: int = Field(default=16, ge=2, le=64)
    milvus_hnsw_ef_construction: int = Field(default=200, ge=8, le=1000)
    milvus_search_ef: int = Field(default=64, ge=1, le=1000)
    milvus_batch_size: int = Field(default=200, ge=1, le=5000)
    milvus_drop_collection_on_rebuild: bool = False
    api_base_url: str = "http://localhost:8000"

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.llm_total_timeout <= self.llm_connect_timeout:
            raise ValueError("LLM_TOTAL_TIMEOUT must be greater than LLM_CONNECT_TIMEOUT")
        if self.rag_chunk_overlap >= self.rag_chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be smaller than RAG_CHUNK_SIZE")
        if self.rag_min_chunk_chars > self.rag_chunk_size:
            raise ValueError("RAG_MIN_CHUNK_CHARS must not be greater than RAG_CHUNK_SIZE")
        if self.embedding_total_timeout <= self.embedding_connect_timeout:
            raise ValueError("EMBEDDING_TOTAL_TIMEOUT must be greater than EMBEDDING_CONNECT_TIMEOUT")
        if self.app_env != "production":
            return self

        if self.database_url.startswith("sqlite"):
            raise ValueError("production environment must not use SQLite DATABASE_URL")
        if not self.llm_api_key.strip():
            raise ValueError("production environment requires LLM_API_KEY")
        if self.llm_mock_mode:
            raise ValueError("production environment must not enable LLM_MOCK_MODE")
        if self.rag_allow_auto_build:
            raise ValueError("production environment must not enable RAG_ALLOW_AUTO_BUILD")
        if self.embedding_provider == "mock":
            raise ValueError("production environment must not use mock EMBEDDING_PROVIDER")
        if not self.embedding_api_key.strip():
            raise ValueError("production environment requires EMBEDDING_API_KEY")
        if self.milvus_drop_collection_on_rebuild:
            raise ValueError("production environment must not enable MILVUS_DROP_COLLECTION_ON_REBUILD")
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
