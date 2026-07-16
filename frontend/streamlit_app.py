from __future__ import annotations

import os

import requests
import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
DEMO_QUERY = "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。"

st.set_page_config(page_title="医疗咨询智能分析 Agent 平台", layout="wide")
st.title("医疗咨询智能分析 Agent 平台 MVP")
st.warning(
    "本系统仅用于医疗咨询项目资料整理、知识检索和方案生成，不能用于疾病诊断、治疗建议或临床决策。所有输出必须由专业顾问进行人工审核。"
)
st.caption("所有专家、医院、客户和项目数据均为模拟数据。")

query = st.text_area("客户需求", value=DEMO_QUERY, height=160)

if st.button("运行 Agent", type="primary"):
    with st.status("工作流执行中", expanded=True) as status:
        st.write("1. 需求分析与结构化")
        st.write("2. 项目规划")
        st.write("3. 知识库检索")
        st.write("4. 专家匹配")
        st.write("5. Proposal 初稿生成")
        response = requests.post(
            f"{API_BASE_URL}/api/v1/agent/run",
            json={"query": query},
            timeout=120,
        )
        response.raise_for_status()
        result = response.json()
        status.update(label="工作流已完成", state="complete")

    st.subheader("需求分析结果")
    st.json(result["requirement"])

    st.subheader("执行计划")
    st.dataframe(result["plan"], use_container_width=True)

    st.subheader("知识检索结果")
    st.dataframe(result["knowledge_results"], use_container_width=True)

    st.subheader("专家匹配结果")
    st.dataframe(result["expert_results"], use_container_width=True)

    st.subheader("Proposal Markdown")
    st.markdown(result["proposal"])
    st.download_button(
        "下载 Proposal Markdown",
        data=result["proposal"],
        file_name=f"proposal_{result['request_id']}.md",
        mime="text/markdown",
    )
