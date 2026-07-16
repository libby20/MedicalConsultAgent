from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.models.database import Base, Expert, get_session, transaction_scope
from app.repositories.expert_repository import ExpertRepository
from app.utils.exceptions import DatabaseServiceError


def _repository() -> ExpertRepository:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    session = Session()
    session.add_all(
        [
            Expert(
                name="A",
                hospital="H1",
                department="神经内科",
                city="上海",
                disease_fields="阿尔茨海默病",
                project_experience="市场研究",
                years_of_experience=10,
                rating=4.8,
                availability=True,
            ),
            Expert(
                name="B",
                hospital="H2",
                department="肿瘤内科",
                city="北京",
                disease_fields="肺癌",
                project_experience="竞品分析",
                years_of_experience=12,
                rating=4.5,
                availability=False,
            ),
            Expert(
                name="C",
                hospital="H3",
                department="神经内科",
                city="广州",
                disease_fields="阿尔茨海默病",
                project_experience="专家访谈",
                years_of_experience=8,
                rating=4.2,
                availability=True,
            ),
        ]
    )
    session.commit()
    return ExpertRepository(session)


def test_repository_filters_candidates_in_database() -> None:
    results = _repository().search_candidates(
        disease_area="阿尔茨海默病",
        department="神经内科",
        city="上海",
        available_only=True,
        limit=10,
    )

    assert [expert.name for expert in results] == ["A"]


def test_repository_candidate_limit() -> None:
    results = _repository().search_candidates(
        disease_area=None,
        department=None,
        city=None,
        available_only=False,
        limit=2,
    )

    assert len(results) == 2


def test_transaction_scope_rolls_back_on_error() -> None:
    with pytest.raises(RuntimeError):
        with transaction_scope() as session:
            session.add(
                Expert(
                    name="__rollback__",
                    hospital="测试医院",
                    department="测试科室",
                    city="测试城市",
                    disease_fields="测试疾病",
                    project_experience="测试项目",
                    years_of_experience=1,
                    rating=1.0,
                    availability=True,
                )
            )
            raise RuntimeError("force rollback")

    with get_session() as session:
        existing = ExpertRepository(session).get_by_business_key(
            "__rollback__", "测试医院", "测试科室"
        )

    assert existing is None


def test_database_error_is_converted_to_business_error() -> None:
    with pytest.raises(DatabaseServiceError):
        with get_session() as session:
            session.execute(text("select * from definitely_missing_table")).all()
