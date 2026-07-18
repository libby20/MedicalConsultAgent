from __future__ import annotations

from typing import Any

from app.prompts.proposal_prompt import PROPOSAL_SYSTEM_PROMPT
from app.services.llm_service import LLMService


class ProposalAgent:
    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm_service = llm_service or LLMService()

    def generate(
        self,
        user_query: str,
        requirement: dict[str, Any],
        plan: list[dict[str, Any]],
        knowledge_results: list[dict[str, Any]],
        expert_results: list[dict[str, Any]],
        *,
        knowledge_no_answer: bool = False,
    ) -> str:
        llm_text = self.llm_service.chat_text(
            PROPOSAL_SYSTEM_PROMPT,
            f"客户需求：{user_query}\n结构化需求：{requirement}\n计划：{plan}\n知识：{knowledge_results}\n专家：{expert_results}",
            agent_name="ProposalAgent",
            citation_count=len({str(item.get("source", "")) for item in knowledge_results}),
        )
        if llm_text:
            return llm_text
        return self._mock_generate(
            user_query,
            requirement,
            plan,
            knowledge_results,
            expert_results,
            knowledge_no_answer=knowledge_no_answer,
        )

    def _mock_generate(
        self,
        user_query: str,
        requirement: dict[str, Any],
        plan: list[dict[str, Any]],
        knowledge_results: list[dict[str, Any]],
        expert_results: list[dict[str, Any]],
        *,
        knowledge_no_answer: bool = False,
    ) -> str:
        sources = sorted({str(item["source"]) for item in knowledge_results})
        source_text = "、".join(sources) if sources else "当前内部知识库未提供充分依据"
        reference_lines = self._reference_lines(knowledge_results)
        reference_marker = " [E1]" if reference_lines else ""
        topics = requirement.get("research_topics") or ["需求澄清"]
        expert_lines = "\n".join(
            f"- {item['name']}｜{item['department']}｜{item['city']}｜匹配分 {item['score']}｜{', '.join(item['match_reasons'])}"
            for item in expert_results
        ) or "- 当前未匹配到足够专家，需要顾问补充专家库。"
        plan_lines = "\n".join(f"- {task['description']}" for task in plan)
        evidence_warning = (
            ""
            if knowledge_results and not knowledge_no_answer
            else "\n\n> 当前内部知识库未提供充分依据，需要顾问进一步补充或人工确认。"
        )

        return f"""# Proposal 初稿：{requirement.get('disease_area', '医疗咨询')}项目

> 本系统仅用于医疗咨询项目资料整理、知识检索和方案生成，不能用于疾病诊断、治疗建议或临床决策。所有输出必须由专业顾问进行人工审核。

## 1. 项目背景
客户原始需求：{user_query}

本初稿基于内部演示知识库检索结果生成，引用来源包括：{source_text}。演示数据不代表真实医疗数据、真实市场规模或真实政策结论。{reference_marker}

## 2. 客户需求理解
- 客户类型：{requirement.get('client_type', '未明确')}
- 疾病领域：{requirement.get('disease_area', '未明确')}
- 项目类型：{requirement.get('project_type', '未明确')}
- 目标市场：{requirement.get('target_market', '未明确')}

## 3. 项目目标
围绕客户提出的关键问题，形成可验证的市场研究、资料梳理、专家访谈和项目建议框架。

## 4. 核心研究问题
{self._bullet_lines(topics)}

## 5. 研究方法
采用案头研究、内部知识库检索、专家访谈设计和顾问人工复核相结合的方法。所有关键结论需由顾问基于可靠来源确认。

## 6. 案头研究方案
优先整理疾病领域、患者分层、竞品格局、市场准入路径和政策环境。当前可参考来源：{source_text}。{reference_marker}

## 7. 专家访谈方案
采用半结构化访谈，覆盖临床认知、诊疗路径、竞品评价、准入障碍和未满足需求。访谈前需完成合规确认。

## 8. 专家类型建议
{expert_lines}

专家信息为模拟数据，不代表真实医生或真实医疗机构。

## 9. 项目执行阶段
{plan_lines}

## 10. 项目时间计划
- 第 1 周：确认需求、跑通资料检索、完成专家访谈名单初筛
- 第 2 周：开展案头研究和访谈提纲设计
- 第 3 周：执行访谈、汇总发现、形成初步洞察
- 第 4 周：完成 Proposal 或研究报告终稿，并进行顾问复核

## 11. 项目交付物
- 项目启动材料
- 研究问题清单
- 知识库检索摘要及来源
- 专家访谈名单和访谈提纲
- Proposal / 报告初稿

## 12. 引用来源
{reference_lines or "- 当前没有可引用的内部知识库证据。"}

## 13. 风险与人工审核提示
- 不得将本系统输出用于疾病诊断、治疗建议或临床决策。
- 不得把演示知识库内容视为真实医疗事实。
- 市场规模、政策判断、竞品表现和医学结论必须由顾问补充权威来源后确认。
{evidence_warning}
"""

    def _bullet_lines(self, items: list[str]) -> str:
        return "\n".join(f"- {item}" for item in items)

    def _reference_lines(self, knowledge_results: list[dict[str, Any]]) -> str:
        lines = []
        for index, item in enumerate(knowledge_results[:5], start=1):
            lines.append(
                f"[E{index}] 《{item.get('title', item.get('source', '内部资料'))}》，"
                f"section={item.get('section_title') or '未标注'}，"
                f"source={item.get('source', 'unknown')}，"
                f"version={item.get('document_version', '1.0')}，"
                f"document_id={item.get('document_id', 'unknown')}，"
                f"chunk_id={item.get('chunk_id', 'unknown')}"
            )
        return "\n".join(lines)
