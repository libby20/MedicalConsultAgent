from __future__ import annotations

from app.tools.expert_matching_tool import ExpertMatchingTool


def test_expert_matching_orders_by_weighted_score() -> None:
    results = ExpertMatchingTool().match(
        disease_area="阿尔茨海默病", department="神经内科", top_k=5
    )

    assert len(results) == 5
    assert results[0]["score"] >= results[-1]["score"]
    assert "疾病领域匹配" in results[0]["match_reasons"]
    assert "专家信息为模拟数据" in results[0]["disclaimer"]
