from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.database import get_session
from app.repositories.expert_repository import ExpertRepository


class ExpertMatchingTool:
    def __init__(self, session: Session | None = None) -> None:
        self.session = session

    def match(
        self,
        disease_area: str,
        department: str | None = None,
        city: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, object]]:
        if self.session is not None:
            return self._match_with_session(self.session, disease_area, department, city, top_k)
        with get_session() as session:
            return self._match_with_session(session, disease_area, department, city, top_k)

    def _match_with_session(
        self,
        session: Session,
        disease_area: str,
        department: str | None,
        city: str | None,
        top_k: int,
    ) -> list[dict[str, object]]:
        candidate_limit = max(top_k * 5, 20)
        experts = ExpertRepository(session).search_candidates(
            disease_area=disease_area or None,
            department=department,
            city=city,
            available_only=False,
            limit=candidate_limit,
        )
        scored = [self._score_expert(expert, disease_area, department, city) for expert in experts]
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    def _score_expert(
        self, expert: object, disease_area: str, department: str | None, city: str | None
    ) -> dict[str, object]:
        score = 0.0
        reasons: list[str] = []
        disease_fields = str(getattr(expert, "disease_fields"))
        project_experience = str(getattr(expert, "project_experience"))

        if disease_area and disease_area in disease_fields:
            score += 40
            reasons.append("疾病领域匹配")
        if department and department in str(getattr(expert, "department")):
            score += 25
            reasons.append("科室匹配")
        elif not department and disease_area and disease_area in disease_fields:
            score += 12
            reasons.append("相关科室可进一步确认")
        if city and city == getattr(expert, "city"):
            score += 10
            reasons.append("城市匹配")
        if any(keyword in project_experience for keyword in ["市场研究", "市场准入", "竞品分析", "专家访谈"]):
            score += 15
            reasons.append("具有咨询项目经验")
        score += min(float(getattr(expert, "rating")) / 5 * 10, 10)
        if getattr(expert, "availability"):
            reasons.append("近期可访谈")
        else:
            score -= 8
            reasons.append("档期需确认")

        return {
            "id": int(getattr(expert, "id")),
            "name": str(getattr(expert, "name")),
            "hospital": str(getattr(expert, "hospital")),
            "department": str(getattr(expert, "department")),
            "city": str(getattr(expert, "city")),
            "score": round(score, 1),
            "rating": float(getattr(expert, "rating")),
            "availability": bool(getattr(expert, "availability")),
            "match_reasons": reasons,
            "disclaimer": "专家信息为模拟数据，不代表真实医生或真实医疗机构。",
        }
