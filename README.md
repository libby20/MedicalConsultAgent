# Medical Consulting Agent Platform

医疗咨询智能分析 Agent 平台 MVP。输入客户需求后，系统会完成需求结构化、任务规划、知识库检索、专家匹配和 Proposal 初稿生成。

> 本系统仅用于医疗咨询项目资料整理、知识检索和方案生成，不能用于疾病诊断、治疗建议或临床决策。所有输出必须由专业顾问进行人工审核。所有专家、医院、客户和项目数据均为模拟数据。

## MVP 范围

- Requirement Agent：结构化客户需求，Mock 模式可运行。
- Planner Agent：有限状态任务规划。
- Knowledge Agent：加载 Markdown/TXT/PDF，使用本地轻量向量索引检索并返回来源。
- Expert Matching Agent：SQLite 模拟专家库，按疾病、科室、城市、项目经验和评分加权匹配。
- Proposal Agent：生成 Markdown 初稿，依据不足时提示人工确认。

暂不实现 Redis、Neo4j、MCP、多 Agent 并行、自主反思、登录、多租户、Kubernetes 或真实医疗系统接入。

## 架构图

```mermaid
flowchart TD
    A["客户需求输入"] --> B["Requirement Agent"]
    B --> C["Planner Agent"]
    C --> D["Knowledge Agent"]
    D --> E["Expert Matching Agent"]
    E --> F["Proposal Agent"]
    F --> G["FastAPI / Streamlit 展示"]
    D --> H["本地知识库 + TF-IDF 向量索引"]
    E --> I["SQLite 模拟专家库"]
```

## 本地启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

python scripts/init_database.py
python scripts/build_vector_index.py

python -m uvicorn app.main:app --reload
```

前端：

```bash
python -m streamlit run frontend/streamlit_app.py
```

访问：

- FastAPI：http://localhost:8000
- Swagger：http://localhost:8000/docs
- Streamlit：http://localhost:8501

## Docker 启动

```bash
cp .env.example .env
docker compose up --build
```

Docker Compose 包含 `api` 和 `frontend` 两个服务，并通过 `./data` 持久化 SQLite 和本地向量索引。

## API

健康检查：

```http
GET /health
```

完整 Agent：

```http
POST /api/v1/agent/run
Content-Type: application/json

{
  "query": "某药企计划对一款用于治疗阿尔茨海默病的新药进行中国市场研究，希望分析目标患者规模、主要竞品、市场准入政策，并访谈相关领域专家。"
}
```

知识检索：

```http
POST /api/v1/knowledge/search
```

专家匹配：

```http
POST /api/v1/experts/match
```

## LLM 配置

默认 `.env.example` 使用 Mock 模式，无需外部 API Key 即可跑通完整演示。

```env
LLM_MOCK_MODE=true
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

若要接入 OpenAI-compatible API，将 `LLM_MOCK_MODE=false` 并填写 Key、Base URL 和模型名。代码不会硬编码任何 Key。

## 测试

```bash
pytest
```

覆盖内容：

- Requirement Agent 必填字段
- Expert Matching 加权排序
- Knowledge Search 返回来源
- LangGraph/回退工作流完整执行
- Mock 模式不依赖外部 API

## 演示步骤

1. 打开 Streamlit 页面。
2. 保留默认示例需求或输入新的医疗咨询需求。
3. 点击“运行 Agent”。
4. 查看结构化需求、执行计划、知识检索来源、专家匹配原因和 Proposal Markdown。
5. 点击下载按钮导出 Proposal 初稿。

## 后续规划

- 替换 ClassificationTool 为真实 BERT 分类服务。
- 将本地轻量索引替换为 Chroma、FAISS 或 Milvus。
- 接入真实知识库权限控制和文档版本管理。
- 接入真实专家系统前增加合规审核、脱敏和授权流程。
- 根据生产需求再评估 Redis、Neo4j、MCP、复杂多 Agent 或长期记忆。
