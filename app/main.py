from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
except ImportError as exc:  # pragma: no cover
    raise RuntimeError("FastAPI is required to run the API. Install requirements.txt first.") from exc

from app.api.routes import router
from app.config.settings import settings
from app.models.database import check_database_connection
from app.services.llm_client import close_llm_client, initialize_llm_client
from app.services.retriever_factory import close_retriever, get_retriever, initialize_retriever
from app.utils.exceptions import AppError
from app.utils.logger import get_logger
from app.utils.request_context import reset_request_id, set_request_id

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app_: FastAPI):
    initialize_llm_client()
    initialize_retriever()
    app_.state.llm_client_initialized = True
    app_.state.retriever_initialized = True
    try:
        yield
    finally:
        close_retriever()
        close_llm_client()
        app_.state.llm_client_initialized = False
        app_.state.retriever_initialized = False


app = FastAPI(
    title=settings.app_name,
    description="医疗咨询智能分析 Agent 平台 MVP",
    version=settings.app_version,
    lifespan=lifespan,
)
app.state.initialized = True
app.state.llm_client_initialized = False
app.state.retriever_initialized = False


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    token = set_request_id(request_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        reset_request_id(token)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs_url": "/docs",
    }


@app.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready")
def health_ready() -> JSONResponse:
    checks = _readiness_checks()
    ready = all(checks.values())
    status_code = 200 if ready else 503
    return JSONResponse(
        status_code=status_code,
        content={"status": "ready" if ready else "unready", "checks": checks},
    )


def _readiness_checks() -> dict[str, bool]:
    knowledge_dir = _resolve_path(settings.rag_knowledge_path)
    retriever = get_retriever()
    checks = {
        "initialized": bool(getattr(app.state, "initialized", False)),
        "knowledge_dir": knowledge_dir.exists() and knowledge_dir.is_dir(),
        "rag_index": retriever.health_check(),
        "database": check_database_connection(),
    }
    return checks


def _resolve_path(path: str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return settings.project_root / candidate


app.include_router(router)
