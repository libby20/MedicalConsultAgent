from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Boolean, Float, Index, Integer, String, Text, UniqueConstraint, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config.settings import Settings, settings
from app.utils.exceptions import DatabaseServiceError
from app.utils.logger import get_logger

logger = get_logger(__name__)


class Base(DeclarativeBase):
    pass


class Expert(Base):
    __tablename__ = "experts"
    __table_args__ = (
        UniqueConstraint("name", "hospital", "department", name="uq_experts_business_key"),
        Index("ix_experts_department", "department"),
        Index("ix_experts_city", "city"),
        Index("ix_experts_availability", "availability"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    hospital: Mapped[str] = mapped_column(String(160), nullable=False)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    disease_fields: Mapped[str] = mapped_column(Text, nullable=False)
    project_experience: Mapped[str] = mapped_column(Text, nullable=False)
    years_of_experience: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    availability: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


def get_engine(database_url: str | None = None, config: Settings | None = None) -> Engine:
    active_settings = config or settings
    url = database_url or active_settings.database_url
    connect_args: dict[str, Any] = {}
    engine_kwargs: dict[str, Any] = {
        "echo": active_settings.db_echo,
        "future": True,
    }

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        connect_args["connect_timeout"] = min(active_settings.db_pool_timeout, 10)
        engine_kwargs.update(
            {
                "pool_size": active_settings.db_pool_size,
                "max_overflow": active_settings.db_max_overflow,
                "pool_timeout": active_settings.db_pool_timeout,
                "pool_recycle": active_settings.db_pool_recycle,
                "pool_pre_ping": active_settings.db_pool_pre_ping,
            }
        )

    logger.info(
        "database_engine_configured",
        extra={
            "event": "database_engine_configured",
            "database": active_settings.sanitized_database_info,
        },
    )
    return create_engine(url, connect_args=connect_args, **engine_kwargs)


engine = get_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def init_db() -> None:
    if settings.is_production:
        raise DatabaseServiceError("Production database schema must be managed by Alembic")
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception(
            "database_session_failed",
            extra={"event": "database_session_failed", "error_code": "DATABASE_OPERATION_FAILED"},
        )
        raise DatabaseServiceError() from exc
    finally:
        session.close()


@contextmanager
def transaction_scope() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception(
            "database_transaction_failed",
            extra={"event": "database_transaction_failed", "error_code": "DATABASE_TRANSACTION_FAILED"},
        )
        raise DatabaseServiceError() from exc
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connection() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        logger.warning(
            "database_health_check_failed",
            extra={"event": "database_health_check_failed", "error_code": "DATABASE_HEALTH_CHECK_FAILED"},
        )
        return False
