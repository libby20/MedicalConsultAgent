from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.database import Expert


class ExpertRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_experts(self) -> list[Expert]:
        return self.session.query(Expert).all()

    def replace_all(self, experts: list[dict[str, object]]) -> None:
        self.session.query(Expert).delete()
        self.session.add_all([Expert(**expert) for expert in experts])
        self.session.commit()
