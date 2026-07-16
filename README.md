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

alembic upgrade head
python scripts/seed_experts.py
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

Docker 镜像构建和 API 容器启动不会自动建表、清空或覆盖专家数据。数据库结构迁移和演示数据写入需要显式执行：

```bash
docker compose run --rm api alembic upgrade head
docker compose run --rm api python scripts/seed_experts.py
```

如确实需要替换本地演示专家数据，可在非生产环境显式执行：

```bash
python scripts/seed_experts.py --replace
```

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

## 数据库与迁移

开发和测试环境默认使用 SQLite：

```env
DATABASE_URL=sqlite:///./data/app.db
```

MySQL 8 可通过环境变量连接，本项目本阶段只提供兼容代码和迁移脚本，不声称已完成 MySQL 实例验证：

```env
DATABASE_URL=mysql+pymysql://username:password@mysql-host:3306/medical_agent?charset=utf8mb4
```

连接池配置：

```env
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_TIMEOUT=30
DB_POOL_RECYCLE=1800
DB_POOL_PRE_PING=true
DB_ECHO=false
```

数据库结构只能通过 Alembic 管理：

```bash
alembic upgrade head
alembic current
alembic history
alembic downgrade -1
```

生产环境禁止使用 SQLite，禁止通过 `Base.metadata.create_all()` 自动建表，禁止启动时覆盖专家数据。演示专家数据通过显式 seed 命令写入，默认幂等 upsert，不会删除已有数据。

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
