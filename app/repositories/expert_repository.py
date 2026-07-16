from __future__ import annotations

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models.database import Expert


class ExpertRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def search_candidates(
        self,
        disease_area: str | None,
        department: str | None,
        city: str | None,
        available_only: bool = False,
        limit: int = 50,
    ) -> list[Expert]:
        statement = select(Expert)

        relevance_filters = []
        if disease_area:
            relevance_filters.append(Expert.disease_fields.contains(disease_area))
        if department:
            relevance_filters.append(Expert.department.contains(department))

        if relevance_filters:
            statement = statement.where(or_(*relevance_filters))
        if city:
            statement = statement.where(Expert.city == city)
        if available_only:
            statement = statement.where(Expert.availability.is_(True))

        statement = statement.order_by(Expert.rating.desc(), Expert.id.asc()).limit(limit)
        return list(self.session.scalars(statement).all())

    def get_by_business_key(self, name: str, hospital: str, department: str) -> Expert | None:
        statement = select(Expert).where(
            Expert.name == name,
            Expert.hospital == hospital,
            Expert.department == department,
        )
        return self.session.scalars(statement).one_or_none()

    def upsert_demo_experts(self, experts: list[dict[str, object]]) -> tuple[int, int]:
        inserted = 0
        updated = 0
        for expert_data in experts:
            existing = self.get_by_business_key(
                name=str(expert_data["name"]),
                hospital=str(expert_data["hospital"]),
                department=str(expert_data["department"]),
            )
            if existing is None:
                self.session.add(Expert(**expert_data))
                inserted += 1
                continue
            for key, value in expert_data.items():
                setattr(existing, key, value)
            updated += 1
        return inserted, updated

    def replace_all_demo_experts(self, experts: list[dict[str, object]]) -> int:
        self.session.execute(delete(Expert))
        self.session.add_all([Expert(**expert) for expert in experts])
        return len(experts)
