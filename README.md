# Medical Consulting Agent Platform

医疗咨询智能分析 Agent 平台 MVP。输入客户需求后，系统会完成需求结构化、任务规划、知识库检索、专家匹配和 Proposal 初稿生成。

> 本系统仅用于医疗咨询项目资料整理、知识检索和方案生成，不能用于疾病诊断、治疗建议或临床决策。所有输出必须由专业顾问进行人工审核。所有专家、医院、客户和项目数据均为模拟数据。

## MVP 范围

- Requirement Agent：结构化客户需求，Mock 模式可运行。
- Planner Agent：有限状态任务规划。
- Knowledge Agent：加载 Markdown/TXT/PDF，使用统一 Retriever 接口和本地 TF-IDF 索引检索，返回可追溯 Evidence。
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
    D --> H["本地知识库 + Retriever 接口"]
    H --> J["当前实现：TF-IDF 索引 + manifest"]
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
docker compose run --rm api python scripts/build_vector_index.py --force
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

该接口保留兼容字段 `results`，并额外返回结构化 `retrieval_response`，包含 `evidences`、`no_answer`、`index_version`、`retrieval_method` 和耗时等信息。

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

## RAG 文档治理与索引

当前默认检索后端仍然是本地 TF-IDF。项目已新增 Embedding 抽象和 Milvus Retriever 兼容实现，但只有显式设置 `RAG_RETRIEVER_TYPE=milvus` 时才会连接外部 Milvus。本阶段不接入 Elasticsearch、Hybrid Search、RRF、Reranker、Redis、Neo4j 或消息队列。

```env
RAG_RETRIEVER_TYPE=tfidf
RAG_KNOWLEDGE_PATH=./data/knowledge
RAG_INDEX_PATH=./data/vector_store
RAG_TOP_K=5
RAG_MIN_SCORE=0.15
RAG_MIN_EVIDENCE_COUNT=1
RAG_CHUNK_SIZE=800
RAG_CHUNK_OVERLAP=120
RAG_MIN_CHUNK_CHARS=80
RAG_ALLOW_AUTO_BUILD=false
RAG_FAIL_ON_STALE_INDEX=true
```

索引构建必须显式执行：

```bash
python scripts/build_vector_index.py --backend tfidf --dry-run
python scripts/build_vector_index.py --backend tfidf --force
python scripts/build_vector_index.py --backend milvus --force
```

构建后会生成对应后端的 manifest。TF-IDF 后端生成本地 pickle；Milvus 后端写入外部 Collection，并在本地记录等价 manifest。manifest 记录索引版本、构建时间、文档数量、Chunk 数量、分块配置和 source checksum。生产环境不允许请求过程中静默自动构建索引；索引缺失、损坏或过期时 `/health/ready` 会显示不就绪。

文档和 Chunk ID 规则：

- `document_id` 基于知识库相对路径的规范化 hash 生成，因此同一路径下文档内容不变时 ID 稳定；路径变化会产生新的 `document_id`。
- `checksum` 基于清洗后的文档内容生成，内容变化后会变化。
- `chunk_id` 由 `document_id + chunk_index + chunk 内容 hash` 生成，Chunk 内容变化后会变化。
- API 不暴露本机绝对路径，只返回知识库相对 `source`。

离线评测：

```bash
python scripts/evaluate_retrieval.py --top-k 3
```

评测脚本会读取 `data/evaluation/rag_eval_demo.json`，输出每条 query 的命中明细以及 HitRate@K、Recall@K、MRR。该评测集仅用于验证链路，不代表真实检索质量。

### Embedding 与 Milvus

默认开发和测试环境使用稳定的 mock embedding，同一文本会得到相同向量，便于离线测试。生产环境禁止使用 mock embedding，必须配置 OpenAI-compatible Embedding API。

```env
EMBEDDING_PROVIDER=mock
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL=mock-embedding-v1
EMBEDDING_DIMENSION=384
EMBEDDING_BATCH_SIZE=32
```

Milvus 通过外部服务连接，本项目的 docker-compose 不创建 Milvus 容器：

```env
MILVUS_HOST=localhost
MILVUS_PORT=19530
MILVUS_COLLECTION=medical_knowledge_chunks
MILVUS_METRIC_TYPE=COSINE
MILVUS_INDEX_TYPE=HNSW
MILVUS_HNSW_M=16
MILVUS_HNSW_EF_CONSTRUCTION=200
MILVUS_SEARCH_EF=64
MILVUS_BATCH_SIZE=200
MILVUS_DROP_COLLECTION_ON_REBUILD=false
```

Milvus Collection 以 `chunk_id` 作为主键，保存 `document_id`、`content`、`source`、`title`、`document_type`、`disease_area`、`project_type`、`access_level`、`document_version`、`checksum`、`chunk_index`、`page_number`、`section_title` 和 `embedding`。`disease_area` 与 `project_type` 当前使用管道分隔字符串保存，用于基础过滤；未来如果过滤需求复杂，可改为专门的元数据存储或更细粒度字段。

默认索引策略是 HNSW + COSINE。HNSW 适合当前在线向量检索接口的低延迟探索；`M` 控制图连接数，`efConstruction` 影响构建质量和成本，`efSearch` 影响查询召回和耗时。这些只是开发默认值，不代表生产最优参数，真实生产需要基于数据规模和压测调整。COSINE 分数越大表示越相关；如果切换为 L2，代码会转换为 `1 / (1 + distance)` 作为统一 score。

## 测试

```bash
pytest
```

覆盖内容：

- Requirement Agent 必填字段
- Expert Matching 加权排序
- Knowledge Search 返回可追溯 Evidence
- Embedding mock / OpenAI-compatible 错误分类
- Milvus Retriever 的 Fake client 单元测试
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
- 基于真实 Milvus 环境做集成验证和压测。
- 接入真实知识库权限控制和文档版本管理。
- 接入真实专家系统前增加合规审核、脱敏和授权流程。
- 根据生产需求再评估 Redis、Neo4j、MCP、复杂多 Agent 或长期记忆。
