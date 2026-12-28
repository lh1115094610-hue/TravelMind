# TravelMind —— 个人旅行规划助手

基于 LangGraph 的多 Agent 旅行规划服务。用户用自然语言描述出行需求，服务逐步确认出发地、目的地、交通方式和游玩天数，最终产出逐日行程，并通过 SSE 把过程实时推给前端。

## 功能概览

- 用户注册、登录与 JWT 鉴权
- 会话与消息管理，支持软删除
- 全国 342 个地级市数据，Redis 缓存
- 意图识别：确认语、查票、天气、改天数、换/加目的地
- 多 Agent 编排：对话路由、目的地确认、交通确认、需求确认、行程生成
- 工具与 MCP 集成：高德地图与天气、航班、酒店、门票等
- 行程清单持久化与结构化返回
- 统一响应体 `{code, msg, data}`、全局异常处理、Prometheus 指标

## 技术栈

| 类别 | 选型 |
| --- | --- |
| Web 框架 | FastAPI 0.124 + Uvicorn |
| Agent 编排 | LangGraph 1.0 + LangChain 1.2 |
| 模型 | 阿里云百炼 Qwen、DeepSeek（OpenAI 兼容接口） |
| 数据库 | PostgreSQL 17 + pgvector，SQLAlchemy 2.0 异步 |
| 检查点 | langgraph-checkpoint-postgres |
| 缓存 | Redis 5.0 |
| 外部能力 | 高德开放平台、飞常准、AIGOHOTEL、MCP 协议 |
| 观测 | Loguru、LangSmith、Prometheus |

## 目录结构

```
knowgo_travel_backend/
├── app/
│   ├── main.py              # FastAPI 入口、中间件、路由注册、生命周期
│   ├── run.py               # 启动脚本（Windows 强制 Selector 事件循环）
│   ├── config.py            # pydantic-settings 配置
│   ├── agents/              # Agent 定义、路由、handoff 步骤配置
│   ├── api/                 # 依赖注入与 v1 路由
│   ├── capabilities/        # 技能（skill_ui）能力实现
│   ├── core/                # 事件流、意图、模型工厂、检查点、指标、响应
│   ├── data/                # 全国城市清单
│   ├── mcp_core/            # MCP 客户端与工具隔离加载
│   ├── models/              # SQLAlchemy 模型
│   ├── schemas/             # Pydantic 出入参
│   ├── scripts/             # 运维脚本（城市预热、地图地址迁移）
│   ├── services/            # 业务服务层
│   ├── tools/               # 本地工具（车次解析、行程补位、回复清理等）
│   └── utils/               # 日志、安全工具
├── scripts/                 # 第 1~12 章课程演示脚本，共 87 个
├── tests/                   # pytest 用例与离线夹具
├── pages/                   # 各章前端演示页（单文件 HTML）
├── image/                   # 运行期生成的地图封面图（静态托管）
├── init.sql                 # 建库建表参考脚本
├── pyproject.toml
└── uv.lock
```

## 快速开始

### 1. 环境要求

- Python 3.13
- [uv](https://docs.astral.sh/uv/)
- Docker（PostgreSQL 与 Redis）

数据库容器约定：宿主端口 `5433`（避开本机原生 PostgreSQL 的 5432），数据目录 `D:\docker-data\postgres`。

```powershell
docker run -d --name travel_postgres `
  -e POSTGRES_DB=travel_planner_db `
  -e POSTGRES_USER=travel_user `
  -e POSTGRES_PASSWORD=travel123456 `
  -p 5433:5432 `
  -v D:\docker-data\postgres:/var/lib/postgresql/data `
  pgvector/pgvector:pg17

docker run -d --name travel_redis -p 6379:6379 redis:7
```

### 2. 安装依赖

```powershell
cd d:\knowgo_travel_backend
uv sync
```

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并填写密钥，`.env` 已在 `.gitignore` 中，不会被提交。

| 变量 | 说明 |
| --- | --- |
| `DASHSCOPE_API_KEY` | 主对话模型密钥，配合 `QWEN_BASE_URL` 使用（任选百炼或其它 OpenAI 兼容网关） |
| `BAILIAN_API_KEY` | 百炼 MCP 联网检索密钥，仅 `bailian-websearch` 服务使用 |
| `QWEN_MODEL_NAME` / `QWEN_BASE_URL` | 千问模型名与 OpenAI 兼容端点 |
| `DEEP_SEEK_API_KEY` | DeepSeek 密钥，路由判断与备用模型 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL_NAME` | DeepSeek 端点与模型名 |
| `POSTGRES_HOST` / `POSTGRES_PORT` | 数据库地址与端口，默认 `localhost:5433` |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | 数据库名与账号 |
| `DATABASE_URL` | 完整连接串（运维脚本使用） |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB` | Redis 连接参数 |
| `JWT_SECRET_KEY` | 令牌签名密钥，至少 32 位随机字符 |
| `AMAP_API_KEY` / `AMAP_QPS` | 高德密钥与限流 |
| `QQ_MAP_KEY` | 腾讯位置服务密钥，用于地图封面图 |
| `VARIFLIGHT_API_KEY` | 飞常准航班数据密钥 |
| `AIGOHOTEL_MCP_API` | 酒店 MCP 服务密钥 |
| `TAVILY_API_KEY` | 联网检索密钥 |
| `PUBLIC_BASE_URL` | 对外访问地址，生成图片链接用 |
| `RENDER_CHARS_PER_SECOND` / `RENDER_MAX_SECONDS` | 前端打字机节奏参数 |
| `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` / `LANGSMITH_TRACING` | LangSmith 追踪 |
| `APP_ENV` / `APP_HOST` / `APP_PORT` / `DEBUG` | 应用基础配置 |

生成 JWT 密钥：

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 4. 启动服务

```powershell
# 后端，监听 8000
uv run python -m app.run

# 可选：预热城市缓存
uv run python -m app.scripts.sync_cities
```

启动后：

- 健康检查：http://127.0.0.1:8000/
- 接口文档：http://127.0.0.1:8000/docs
- 指标：http://127.0.0.1:8000/metrics

首次启动会自动创建 LangGraph 检查点表，无需手动建表。

## 接口一览

所有业务接口挂在 `/api/v1` 下，统一返回 `{code, msg, data}`。

| 分组 | 路径 | 说明 |
| --- | --- | --- |
| 用户 | `POST /users/register` | 注册，返回令牌与用户信息 |
| 用户 | `POST /users/login` | 登录 |
| 用户 | `GET /users/me` | 当前用户信息 |
| 城市 | `GET /cities?q=` | 全国城市，按城市名或省份模糊匹配 |
| 会话 | `POST/GET /conversations` | 新建、列表 |
| 会话 | `GET/PATCH/DELETE /conversations/{id}` | 详情、改名、软删除 |
| 消息 | `/messages` | 发送消息并接收 SSE 事件流 |
| 行程 | `/itinerary_plans` | 行程清单读取 |
| 技能 | `/skills` | 技能交互 UI 数据 |
| 地图 | `/maps` | 地图与封面图 |
| 运维 | `GET /metrics` | Prometheus 指标 |

HTTP 状态码约定：`200` 成功、`401` 未登录、`404` 资源不存在、`422` 参数校验失败、`5xx` 服务异常。

## 演示脚本

`scripts/` 按课程章节组织，共 87 个，可直接单独运行：

```powershell
uv run python "scripts/第2章/1.2_db_connect_demo.py"
uv run python "scripts/第3章/4.5_detect_intent_demo.py"
```

| 章节 | 内容 |
| --- | --- |
| 第 1 章 | 工程骨架：响应格式、指标、日志、入口冒烟 |
| 第 2 章 | 数据库、建表、安全工具、登录依赖、用户与会话接口、城市数据 |
| 第 3 章 | 事件格式、事件流、模型工厂、意图识别、模型路由、单轮调度、SSE |
| 第 4 章 | LangGraph 状态、reducer、记忆模型、行程排期 |
| 第 5 章 | 车次解析、航班余票、工具调用与结果清洗 |
| 第 6 章 | MCP 客户端、工具隔离加载、多服务编排 |
| 第 7 章 | 回复清理、进度条、天气块补位、SSE 帧格式 |
| 第 8~9 章 | 目的地/需求确认步骤、技能 UI 交互 |
| 第 10~11 章 | 行程生成、结构补位、行程清单落库 |
| 第 12 章 | 端到端串联与 HTTP 冒烟 |

## 测试

```powershell
uv run pytest tests -q
```

`tests/` 覆盖行程结构校验、路由判断、行程落库三类；`tests/fixtures/offline` 提供不依赖外部服务的离线样本。

## 前端

前端是独立的 Next.js 16 工程（`knowgo_travel_agent_web`），不在本仓库内。拿到前端包后：

```powershell
# 解压后放到 web/ 目录，web/ 已被 .gitignore 忽略
cd web/knowgo_travel_agent_web
npm install
npm run dev          # 默认 http://localhost:3000
```

前端接口地址默认指向 `http://127.0.0.1:8000`，可在页面右上角的地址设置里修改。

地图底图需要在 `web/knowgo_travel_agent_web/.env.local` 中填入腾讯位置服务的 WebGL JS Key：

```
NEXT_PUBLIC_QQ_MAP_KEY=你的钥匙
```

## 常见问题

**启动报 psycopg 连接超时**

Windows 默认的 ProactorEventLoop 不支持 psycopg 异步连接，请用 `python -m app.run` 启动，脚本里手动运行也要先设置 Selector 策略。

**数据库连不上**

确认容器在运行，且 `.env` 的 `POSTGRES_PORT` 是 `5433`。本机若装了原生 PostgreSQL，5432 会被占用，连错端口表现为连接被重置。

**首次启动报 `CREATE INDEX CONCURRENTLY cannot run inside a transaction block`**

检查点连接池必须是自动提交模式，`app/core/checkpointer.py` 已设置 `autocommit=True`。

**城市数据读不到**

Redis 未启动时会自动回落内置清单，功能不受影响；需要缓存时执行 `uv run python -m app.scripts.sync_cities`。
