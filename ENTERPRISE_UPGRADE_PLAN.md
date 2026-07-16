# Enterprise Upgrade Plan

## 评审结论

当前项目是一个可运行的医疗咨询 Agent MVP，架构为 FastAPI API + Streamlit 前端 + LangGraph 顺序工作流 + SQLite 专家库 + 本地 TF-IDF RAG。MVP 主流程已跑通，`agent_env` 下测试结果为 `5 passed`。

当前尚不适合直接作为企业部署版本，主要差距集中在数据库迁移治理、配置校验、LLM 调用韧性、工作流持久化、可观测性、Docker 生产化和异常状态语义。

本计划只评估和规划企业化改造，不在当前阶段加入 Kubernetes、微服务拆分、消息队列、Neo4j 或复杂多 Agent。

## 当前架构图

```mermaid
flowchart TD
    U["用户 / Streamlit"] --> FE["frontend/streamlit_app.py"]
    FE --> API["FastAPI app/main.py"]
    API --> ROUTES["app/api/routes.py"]

    ROUTES --> WF["MedicalConsultingWorkflow app/graph/workflow.py"]
    WF --> REQ["RequirementAgent"]
    WF --> PLAN["PlannerAgent"]
    WF --> RAG["KnowledgeAgent"]
    WF --> EXP["ExpertAgent"]
    WF --> PROP["ProposalAgent"]

    REQ --> LLM["LLMService app/services/llm_service.py"]
    PROP --> LLM

    RAG --> KTOOL["KnowledgeSearchTool"]
    KTOOL --> VEC["LocalVectorIndex app/services/embedding_service.py"]
    VEC --> DOC["DocumentService app/services/document_service.py"]
    DOC --> KD["data/knowledge/*.md"]
    VEC --> PKL["data/vector_store/tfidf_index.pkl"]

    EXP --> ETOOL["ExpertMatchingTool"]
    ETOOL --> REPO["ExpertRepository"]
    REPO --> DB["SQLite data/app.db experts"]

    API --> RESP["AgentRunResponse"]
```

## 完整请求执行链路

1. 用户在 `frontend/streamlit_app.py:21` 点击“运行 Agent”。
2. 前端在 `frontend/streamlit_app.py:28` 通过 `requests.post()` 调用 `POST /api/v1/agent/run`，超时为 120 秒。
3. API 路由在 `app/api/routes.py:27` 接收 `AgentRunRequest`。
4. 路由在 `app/api/routes.py:29` 每次请求新建 `MedicalConsultingWorkflow()` 并调用 `invoke()`。
5. `app/graph/workflow.py:25` 生成 `request_id`，初始化 `AgentState`。
6. LangGraph 在 `app/graph/workflow.py:129` 到 `app/graph/workflow.py:134` 顺序执行节点。
7. `RequirementAgent` 在 `app/agents/requirement_agent.py:20` 调用 LLM；Mock 模式下回退到 `_mock_analyze()`。
8. `PlannerAgent` 在 `app/agents/planner_agent.py:9` 根据结构化需求生成任务列表。
9. `KnowledgeAgent` 在 `app/agents/knowledge_agent.py:13` 生成检索 query，并调用 `KnowledgeSearchTool`。
10. `LocalVectorIndex` 在 `app/services/embedding_service.py:31` 加载或构建 `data/vector_store/tfidf_index.pkl`。
11. `ExpertAgent` 在 `app/agents/expert_agent.py:13` 调用专家匹配。
12. `ExpertMatchingTool` 在 `app/tools/expert_matching_tool.py:22` 获取数据库 session，并通过 `ExpertRepository` 查询专家。
13. `ProposalAgent` 在 `app/agents/proposal_agent.py:13` 生成 Proposal；Mock 模式下使用 `_mock_generate()`。
14. API 在 `app/api/routes.py:30` 到 `app/api/routes.py:39` 返回 `AgentRunResponse`。
15. 前端在 `frontend/streamlit_app.py:37` 到 `frontend/streamlit_app.py:56` 展示需求、计划、知识、专家和 Proposal。

## P0：影响启动或正确性

1. 工作流节点失败后可能仍返回 `completed`

   位置：`app/graph/workflow.py:98` 到 `app/graph/workflow.py:113`，`app/api/routes.py:37`。

   `_guard_node()` 捕获异常后只把错误写入 `errors`，后续节点仍继续执行。如果后续 `generate_proposal` 成功把 `current_step` 设为 `completed`，API 会返回 `status="completed"`，即使前面已有错误。这会影响正确性。

2. RAG 空知识库时会构建失败

   位置：`app/services/embedding_service.py:24` 到 `app/services/embedding_service.py:28`。

   如果 `data/knowledge` 为空或所有文档解析为空，`TfidfVectorizer.fit_transform([])` 会抛错。企业部署时知识库初始化顺序、挂载目录为空都可能触发。

3. 根路径 `/` 返回 404，容易被误判为服务不可用

   位置：`app/api/routes.py:23` 只有 `/health`，没有 `/`。

   不影响 API，但远程部署、负载均衡或人工验收时常会访问根路径，应补充简单首页或重定向到 `/docs`。

## P1：企业部署前必须解决

1. SQLite 替换 MySQL 需要先引入迁移治理

   位置：`app/models/database.py:30` 到 `app/models/database.py:41`，`scripts/init_database.py:236` 到 `scripts/init_database.py:239`。

   当前使用 `Base.metadata.create_all()` 建表，适合 MVP，不适合企业版本。MySQL 需要 Alembic 管理 schema 版本、索引、字段变更和回滚。

2. SQLAlchemy Repository 层只能部分支持平滑切换

   位置：`app/models/database.py:30` 到 `app/models/database.py:33` 已按 URL 区分 SQLite connect_args；`app/repositories/expert_repository.py:12` 只暴露 `list_experts()`。

   优点是 `DATABASE_URL` 可切换，Repository 已隔离一层。问题是查询全部专家后在 Python 内打分，数据量上来后 MySQL 也会被全表读取拖慢。

3. 缺少 Alembic

   当前仓库没有 `alembic.ini` 或 `alembic/` 目录。

   企业化应在第一阶段加入 Alembic，禁止生产启动时自动 `create_all()` 或每次 `replace_all()` 覆盖数据。

4. 配置存在硬编码和缺少强校验

   位置：`app/config/settings.py:23` 到 `app/config/settings.py:34`。

   默认 `DATABASE_URL=sqlite:///./data/app.db`、`LLM_BASE_URL=https://api.openai.com/v1`、`LLM_MODEL=gpt-4o-mini`、`VECTOR_STORE_PATH=./data/vector_store`。虽然来自环境变量，但没有使用 `pydantic-settings` 做类型校验、必填校验、环境分层和生产安全约束。

5. LangGraph 状态不可持久化

   位置：`app/graph/workflow.py:122` 到 `app/graph/workflow.py:135`。

   当前 `graph.compile()` 没有 checkpointer，也没有 run/session 表。请求中断后无法恢复，无法审计每个节点输入输出。

6. LLM 调用韧性不足

   位置：`app/services/llm_service.py:33` 到 `app/services/llm_service.py:54`。

   有固定 `timeout=60`，但没有重试、退避、连接池、错误体记录、JSON 结构保护、供应商错误分类，也没有 request_id 贯穿日志。

7. 日志不满足企业排障

   位置：`app/utils/logger.py:12` 到 `app/utils/logger.py:18`，`app/graph/workflow.py:104` 到 `app/graph/workflow.py:110`。

   当前日志只有时间、级别、模块、消息。没有 `request_id`、节点耗时、输入输出摘要、错误码、LLM 延迟、RAG 命中数。

8. Docker 不适合直接远程生产部署

   位置：`Dockerfile`、`docker-compose.yml`。

   当前镜像内 `RUN python scripts/init_database.py && python scripts/build_vector_index.py`，Compose 启动时也再次初始化数据库和索引。远程 Linux 部署时会覆盖/重建演示数据，且没有 `.dockerignore`、healthcheck、非 root 用户、版本锁定策略、生产 gunicorn/uvicorn worker 配置。

## P2：性能与可维护性改进

1. Workflow 每次请求重新构造 Agent 和 Graph

   位置：`app/api/routes.py:29`。

   可运行，但有额外开销；企业版本应使用应用生命周期初始化可复用服务。

2. RAG 每次搜索都从 pickle 反序列化

   位置：`app/services/embedding_service.py:35` 到 `app/services/embedding_service.py:36`。

   小数据没问题，企业文档量增加后应缓存索引或切换可持久向量库。

3. RAG 来源引用粒度不足

   位置：`app/services/document_service.py:38`，`app/services/embedding_service.py:45` 到 `app/services/embedding_service.py:49`。

   当前只有 `source`、`content`、`score`，缺少 chunk_id、页码、段落位置、文档版本、更新时间。

4. RAG 无答案处理不完整

   位置：`app/services/embedding_service.py:51` 只过滤 `score > 0`；`app/agents/proposal_agent.py:45` 到 `app/agents/proposal_agent.py:49` 只在无结果时提示。

   缺少低置信度阈值、结果不足原因和可解释 fallback。

5. 专家匹配全量读取

   位置：`app/repositories/expert_repository.py:12`，`app/tools/expert_matching_tool.py:33`。

   当前先 `all()` 再 Python 打分，适合几十条模拟数据，不适合真实专家库。

6. 前端异常体验较弱

   位置：`frontend/streamlit_app.py:28` 到 `frontend/streamlit_app.py:34`。

   `raise_for_status()` 会直接抛异常，缺少用户友好的错误展示、request_id 展示和重试提示。

## P3：后续增强能力

1. 引入正式认证、权限和审计，但当前阶段不做复杂多租户。
2. 引入真实知识库权限、文档版本和脱敏流程。
3. 支持 Proposal 导出为 docx/pdf，并保留生成记录。
4. 支持后台管理专家库和知识库重建索引。
5. 支持更稳健的分类器替代 `ClassificationTool` 当前关键词规则。

## 工作流错误模型设计

企业化阶段应引入统一结构化 `WorkflowError`，替代当前 `errors: list[str]`。

建议结构：

```python
class WorkflowError(BaseModel):
    error_code: str
    node_name: str
    message: str
    retryable: bool
    timestamp: datetime
```

字段含义：

- `error_code`：稳定错误码，例如 `LLM_TIMEOUT`、`RAG_INDEX_EMPTY`、`DB_CONNECTION_FAILED`。
- `node_name`：发生错误的工作流节点，例如 `requirement_analysis`、`knowledge_retrieval`。
- `message`：可展示的错误摘要，避免包含密钥、完整 prompt 或敏感数据。
- `retryable`：是否允许用户或系统重试。
- `timestamp`：UTC 时间，便于审计和排障。

当前对应改造点：

- `app/graph/state.py:16` 的 `errors: list[str]` 应替换为 `errors: list[WorkflowError]` 或兼容序列化结构。
- `app/graph/workflow.py:109` 到 `app/graph/workflow.py:113` 应将异常映射为结构化错误。
- `app/models/schemas.py:67` 的 API `errors` 字段应返回结构化数组。

## 工作流状态设计

当前 API 只根据 `current_step == "completed"` 推导 `completed` 或 `failed`，位置是 `app/api/routes.py:37`。企业化阶段应使用明确状态字段。

建议状态：

- `pending`：请求已创建，但尚未进入节点执行。
- `running`：至少一个节点正在执行。
- `completed`：所有核心节点成功，且无阻断错误。
- `partial_success`：核心链路可返回有用结果，但一个或多个可降级节点失败。
- `failed`：核心节点失败，无法生成可信结果。

建议在 `AgentState` 中增加：

```python
status: Literal["pending", "running", "completed", "partial_success", "failed"]
```

状态流转规则：

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> completed
    running --> partial_success
    running --> failed
    partial_success --> [*]
    completed --> [*]
    failed --> [*]
```

## 工作流节点核心性与失败策略

当前节点定义在 `app/graph/workflow.py:122` 到 `app/graph/workflow.py:127`。企业化阶段应显式定义节点策略。

| 节点 | 当前实现 | 是否核心节点 | 失败时是否立即终止 | 是否允许降级 | 是否可返回 partial_success |
| --- | --- | --- | --- | --- | --- |
| `requirement_analysis` | `RequirementAgent.analyze()` | 是 | 是 | 否 | 否 |
| `task_planning` | `PlannerAgent.plan()` | 是 | 是 | 否 | 否 |
| `knowledge_retrieval` | `KnowledgeAgent.retrieve()` | 否，但影响证据质量 | 否 | 是，返回无知识依据提示 | 是 |
| `expert_matching` | `ExpertAgent.match()` | 否，但影响访谈建议 | 否 | 是，返回需人工补充专家库 | 是 |
| `proposal_generation` | `ProposalAgent.generate()` | 是 | 是 | 有条件允许。LLM 失败可降级到模板生成；模板生成失败则终止 | LLM 失败但模板成功时可为 `partial_success` |

具体策略：

- 需求解析失败：无法明确客户需求，应返回 `failed`。
- 任务规划失败：无法形成执行链路，应返回 `failed`。
- 知识检索失败：允许继续专家匹配和 Proposal，但 Proposal 必须声明内部知识库不可用，最终状态为 `partial_success`。
- 专家匹配失败：允许继续 Proposal，但必须提示人工补充专家名单，最终状态为 `partial_success`。
- LLM Proposal 失败：如果模板 fallback 成功，返回 `partial_success`；如果 fallback 也失败，返回 `failed`。

## request_id 贯穿设计

当前 `request_id` 在 `app/graph/workflow.py:27` 内生成，太晚，无法覆盖 API 接入层、前端错误和响应头。企业化阶段应在 FastAPI 中间件或 API 接入层生成。

建议方案：

1. 在 `app/main.py` 增加 request middleware。
2. 优先读取入站 `X-Request-ID`，没有则生成 UUID。
3. 将 `request_id` 写入 `request.state.request_id`。
4. API 响应头统一返回 `X-Request-ID`。
5. `app/api/routes.py` 从 `Request` 获取 `request_id`，传入 `MedicalConsultingWorkflow.invoke()`。
6. `AgentState` 持有同一个 `request_id`。
7. `LLMService`、`KnowledgeSearchTool`、`LocalVectorIndex`、`ExpertRepository` 接收或通过上下文获取 `request_id`。
8. `app/utils/logger.py` 的日志格式包含 `request_id`。

贯穿范围：

- API：请求入口、响应体、响应头。
- LangGraph：`AgentState.request_id`。
- LLM：请求日志、异常日志、耗时日志。
- RAG：检索 query 数、命中数、索引路径、耗时日志。
- Repository：数据库查询耗时、结果数量、错误日志。
- 日志：每条工作流相关日志均包含 `request_id`。
- API 响应头：`X-Request-ID: <request_id>`。

## 重点问题评估

### SQLite 替换 MySQL 的影响

当前 `app/models/database.py:30` 已通过 `DATABASE_URL` 创建 SQLAlchemy engine，理论上能连接 MySQL。但影响包括：

- 需要新增 MySQL driver，例如 `pymysql` 或 `mysqlclient`。
- 需要 Alembic 管理 schema，替代 `create_all()`。
- `Boolean`、`Text`、字符集、索引长度、事务隔离需要验证。
- `scripts/init_database.py` 当前会 `replace_all()`，生产环境不可接受。
- `ExpertRepository.list_experts()` 全表读取会成为性能瓶颈。

结论：可以平滑起步，但不能只改 `DATABASE_URL` 就认为完成 MySQL 企业化。

### SQLAlchemy Repository 是否支持平滑切换

部分支持。`ExpertRepository` 隔离了直接查询，但接口太薄：

- `list_experts()` 返回 ORM 对象，服务层仍依赖模型字段。
- 没有分页、过滤、事务边界、错误封装。
- `replace_all()` 直接 delete + commit，不适合生产数据维护。

结论：Repository 方向正确，但需要扩展为明确的查询接口和事务策略。

### 是否需要 Alembic

需要，且应作为数据库企业化第一步。

当前没有迁移目录，`init_db()` 依赖 `Base.metadata.create_all()`。企业部署必须能回答“当前数据库是什么版本、如何升级、如何回滚”。

### 配置是否存在硬编码

存在 MVP 合理默认，但生产缺少约束。

核心位置是 `app/config/settings.py:25` 到 `app/config/settings.py:34`、`frontend/streamlit_app.py:9`、`docker-compose.yml` environment。

建议改为 `pydantic-settings`，增加 `APP_ENV=production` 下的强校验，例如生产禁止空 `LLM_API_KEY` 且禁止默认 SQLite。

### LangGraph 状态是否可持久化

当前不可持久化。

`AgentState` 在 `app/graph/state.py:6` 到 `app/graph/state.py:16` 是内存 TypedDict，`graph.compile()` 没有 checkpointer。

建议先持久化 run/node execution 到 MySQL，再评估 LangGraph checkpointer。

### LLM 调用是否有超时、重试和错误处理

只有超时和基础 HTTP 状态处理。

`app/services/llm_service.py:49` 有 `timeout=60`，`app/services/llm_service.py:51` 处理 `status_code >= 400`。

缺少 retry/backoff、网络异常捕获、响应结构校验、日志脱敏和耗时记录。

LLM 重试不允许对所有异常统一重试。建议分类：

- 可重试：连接超时、读取超时、HTTP 429、HTTP 500、HTTP 502、HTTP 503、HTTP 504。
- 不可重试：HTTP 400、HTTP 401、HTTP 403、HTTP 404、模型不存在、鉴权失败、请求 JSON 格式错误、prompt 超过上下文、响应 JSON schema 校验失败。
- 需要人工或配置修复：缺少 API key、base URL 无效、模型名错误。

### RAG 是否具备来源引用和无答案处理

部分具备。

`app/services/embedding_service.py:45` 到 `app/services/embedding_service.py:49` 返回 `content/source/score`。

`app/agents/proposal_agent.py:37` 到 `app/agents/proposal_agent.py:49` 会在无知识结果时提示人工确认。

但来源粒度不足，无低置信度阈值，无文档版本和页码，不足以支撑企业审计。

### 日志是否包含 request_id 和节点耗时

不包含。

`request_id` 在 `app/graph/workflow.py:27` 生成，但没有进入日志上下文。

`_guard_node()` 在 `app/graph/workflow.py:104` 和 `app/graph/workflow.py:107` 只记录进入/完成，没有耗时。

### Docker 是否适合部署到远程 Linux 服务器

只能用于演示，不建议直接生产部署。

问题包括无 `.dockerignore`、构建和启动都初始化数据、无 healthcheck、无非 root 用户、无资源限制、无 production worker 配置、SQLite 文件挂载不适合多实例。

Docker 生产化还应增加 FastAPI lifespan、资源释放和优雅关闭设计：

- 在 `app/main.py` 使用 FastAPI lifespan 初始化共享资源，例如 workflow、数据库 engine、RAG 索引句柄。
- 应用关闭时释放数据库连接池、HTTP client、文件句柄和后台任务。
- 容器接收 SIGTERM 后停止接收新请求，等待正在执行的 Agent 请求完成或到达超时。
- Compose 或部署脚本设置合理 `stop_grace_period`。
- healthcheck 应区分进程存活和依赖可用，例如数据库连接检查、RAG 索引可读检查。

### 测试是否覆盖核心链路

覆盖了 MVP happy path，但企业化不足。

当前测试包括需求解析、专家匹配、知识检索、Mock LLM、工作流端到端。缺少 API TestClient 测试、异常分支、真实 LLM mock、数据库迁移、MySQL 兼容、Docker 构建、配置校验、RAG 空库/低分测试。

## 企业化升级计划

### 阶段 1：运行状态语义、配置校验和 API 可观测性

目标：不改变 MVP 主流程，先让错误可见、状态可信。

改造范围：

- `app/config/settings.py` 改为 `pydantic-settings`。
- 增加生产环境配置校验。
- 在 FastAPI 中间件或 API 接入层生成 `request_id`，写入 `X-Request-ID` 响应头。
- `app/graph/state.py` 增加 `pending`、`running`、`completed`、`partial_success`、`failed` 状态。
- 增加结构化 `WorkflowError`。
- `app/graph/workflow.py` 增加节点耗时、request_id 日志上下文。
- 按节点核心性实现失败策略，避免错误被后续节点覆盖。
- `app/api/routes.py` 增加根路径 `/` 或重定向。
- 增加 API 层测试。

可独立运行：仍支持 SQLite、Mock LLM、本地 RAG。

可测试：现有 5 个测试继续通过，新增 API、状态流转和失败分支测试。

可回滚：只涉及配置、状态语义和响应头，不改变数据库 schema。

不破坏 MVP：默认 `.env.example` 仍可一键运行。

### 阶段 2：数据库治理和 MySQL 兼容

目标：让 SQLite 到 MySQL 的迁移可控。

改造范围：

- 增加 Alembic。
- 从当前 `Expert` 模型生成初始迁移。
- 保留 SQLite 本地开发路径。
- 新增 MySQL `DATABASE_URL` 示例。
- 增加数据库连接池配置：`DB_POOL_SIZE`、`DB_MAX_OVERFLOW`、`DB_POOL_TIMEOUT`、`DB_POOL_RECYCLE`、`DB_POOL_PRE_PING`。
- SQLAlchemy engine 对 MySQL 启用 `pool_pre_ping=True`，避免 stale connection。
- 增加连接健康检查，至少提供内部函数或 `/health` 依赖检查，可执行 `SELECT 1`。
- 禁止生产环境自动 `create_all()`。
- 将 `scripts/init_database.py` 改成显式 seed 命令，避免启动时覆盖数据。
- Repository 增加过滤查询，减少全表读取。

可独立运行：SQLite 开发和 MySQL 测试环境都可跑。

可测试：迁移测试、连接健康检查测试、Repository 测试、专家匹配回归测试。

可回滚：Alembic downgrade，保留原 SQLite 文件备份。

不破坏 MVP：开发环境仍可用 seed 数据启动。

### 阶段 3：LLM 服务韧性和安全边界

目标：真实 LLM 接入时可控、可排障、可降级。

改造范围：

- `LLMService` 增加 retry/backoff。
- 重试仅覆盖可重试错误：连接超时、读取超时、429、5xx。
- 不重试不可重试错误：400、401、403、404、请求格式错误、模型名错误、鉴权失败、响应 schema 不合法。
- 区分连接错误、超时、HTTP 错误、响应结构错误。
- 加入请求耗时日志和脱敏。
- `chat_json()` 增加 schema 校验。
- 生产环境禁止无 key 时静默进入 mock，开发环境保留 mock。

可独立运行：Mock 模式继续可用。

可测试：使用 monkeypatch 或等价方式覆盖超时、429、500、401、非法 JSON、schema 不合法。

可回滚：保留原有 LLMService 接口。

不破坏 MVP：Agent 调用方式不变。

### 阶段 4：RAG 来源、无答案和索引治理

目标：让检索结果可引用、可解释、可审计。

改造范围：

- chunk 增加 `chunk_id`、`source`、`position`、可选 `page`。
- 增加最小相似度阈值。
- 无结果或低置信度时返回标准 `no_answer` 结构。
- 索引构建处理空知识库。
- 增加索引元数据：构建时间、文档数量、chunk 数量。
- request_id 贯穿 RAG 日志，记录 query 数、命中数、耗时。
- 保留 TF-IDF，不引入复杂向量库。

可独立运行：仍使用本地 `data/knowledge` 和 `data/vector_store`。

可测试：正常命中、空库、低分、来源引用测试。

可回滚：索引文件可删除后重建，API 结构可向后兼容保留原字段。

不破坏 MVP：前端仍展示知识检索表格。

### 阶段 5：Docker 远程部署最小生产化

目标：支持单机 Linux 服务器真实部署。

改造范围：

- 增加 `.dockerignore`。
- Dockerfile 使用非 root 用户。
- 构建阶段不初始化业务数据。
- Compose 增加 healthcheck。
- 区分 API、frontend、init/seed 命令。
- 增加 FastAPI lifespan，集中管理 workflow、数据库 engine、RAG 索引等资源。
- 增加资源释放和优雅关闭：释放数据库连接池、HTTP client、文件句柄，设置 `stop_grace_period`。
- 增加生产启动命令和环境变量说明。
- 文档说明 `localhost`、`0.0.0.0`、远程服务器端口开放区别。

可独立运行：`docker compose up` 可启动 API + 前端。

可测试：本地 build、healthcheck、API smoke test、容器停止验证。

可回滚：保留当前本地 Python 启动方式。

不破坏 MVP：README 的本地启动流程继续可用。

### 阶段 6：测试矩阵补齐

目标：企业化改造后每阶段都有回归保护。

改造范围：

- 增加 API TestClient 测试。
- 增加工作流异常测试。
- 增加状态流转和 `partial_success` 测试。
- 增加 `WorkflowError` 序列化测试。
- 增加 request_id 响应头和日志上下文测试。
- 增加配置校验测试。
- 增加 Repository 过滤测试。
- 增加数据库连接健康检查测试。
- 增加 RAG 空库和低置信度测试。
- 增加 LLMService 可重试和不可重试错误分支测试。
- 增加 Docker smoke test 文档或脚本。

可独立运行：测试仍可在 `agent_env` 本地执行。

可测试：`python -m pytest` 作为统一入口。

可回滚：测试不影响运行逻辑。

不破坏 MVP：保留现有 happy path 测试。

## 实施约束

1. 每个阶段开始前必须记录本阶段范围，结束后必须记录修改文件、测试结果和回滚方式。
2. 每个阶段必须执行回归测试，至少包括现有 `python -m pytest`。
3. 每个阶段必须可独立运行、可测试、可回滚。
4. 每个阶段不得破坏现有 MVP 主流程。
5. 生产环境禁止自动建表。
6. 生产环境禁止启动时覆盖业务数据。
7. 生产环境禁止无显式配置时静默进入 Mock LLM。
8. 未验证的能力不得在 README、计划或交付说明中标记为已实现。
9. 不为堆砌技术名词引入 Kubernetes、微服务拆分、消息队列、Neo4j 或复杂多 Agent。
10. 所有新增能力必须对应当前仓库中的具体文件、测试和运行命令。

## 不纳入当前阶段的内容

根据当前目标，暂不加入：

- Kubernetes
- 微服务拆分
- 消息队列
- Neo4j
- 复杂多 Agent 并行
- 过度抽象的企业中台能力

## 推荐实施顺序

1. 阶段 1：状态语义、配置、日志、request_id。
2. 阶段 2：Alembic + MySQL 兼容 + 连接池。
3. 阶段 3：LLM 韧性。
4. 阶段 4：RAG 可引用和无答案。
5. 阶段 5：Docker 单机部署、lifespan 和优雅关闭。
6. 阶段 6：测试矩阵补齐。

这个顺序可以保证每一步都可运行、可测试、可回滚，并且不会破坏现有 MVP 主流程。
