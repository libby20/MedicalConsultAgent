from __future__ import annotations

from app.tools.knowledge_search_tool import KnowledgeSearchTool


def test_knowledge_search_returns_sources() -> None:
    results = KnowledgeSearchTool().search("阿尔茨海默病 中国 患者规模 市场研究", top_k=3)

    assert results
    assert all("source" in item for item in results)
    assert any(item["source"] == "alzheimers_market_report.md" for item in results)
