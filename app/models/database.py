from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import Boolean, Column, Float, Integer, String, Text, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config.settings import settings

Base = declarative_base()


class Expert(Base):
    __tablename__ = "experts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False)
    hospital = Column(String(160), nullable=False)
    department = Column(String(80), nullable=False)
    city = Column(String(80), nullable=False)
    disease_fields = Column(Text, nullable=False)
    project_experience = Column(Text, nullable=False)
    years_of_experience = Column(Integer, nullable=False)
    rating = Column(Float, nullable=False)
    availability = Column(Boolean, nullable=False, default=True)


def get_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


engine = get_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
