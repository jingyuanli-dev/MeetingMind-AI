# MeetingMind-AI 技术架构文档

> 产品需求见 [`docs/prd.md`](prd.md)；决策总参考见 [`docs/plan/plan-final.md`](plan/plan-final.md)。**目标工期 1–2 天**，实现可演示 MVP，非核心细节预留接口。选型背景见 [`docs/logs/adr/`](logs/adr/README.md)。

**文档体系**

| 文档 | 职责 |
| --- | --- |
| [prd.md](prd.md) | 产品需求、验收标准 |
| **architecture.md（本文）** | 系统分层、存储策略、后端目录、安全摘要 |
| [ui-spec.md](ui-spec.md) | 前端组件、布局、状态机 |
| [api-spec.md](api-spec.md) | REST/WS 契约、Schema、错误码 |
| [pipeline-design.md](pipeline-design.md) | Pipeline 四阶段详细设计 |

---

## 1. 顶层架构

### 1.1 系统分层

```mermaid
flowchart TB
    subgraph presentation [表现层]
        WebUI[Vue3 Web前端]
    end

    subgraph gateway [接入层]
        REST[REST 上传接口]
        WS[WebSocket 流式通道]
    end

    subgraph application [应用层]
        UploadSvc[上传与文件识别]
        TransParser[转写解析 TranscriptParser]
        MinutesSvc[纪要生成服务]
        StreamSvc[流式事件推送]
    end

    subgraph domain [领域层 app/agent]
        Pre[Preprocessor]
        Cls[SceneClassifier]
        Ext[extract_meeting_minutes]
        Merge[Merger]
        Val[Validator]
    end

    subgraph infrastructure [基础设施层]
        LLM[LLM Provider]
        Storage[文件存储]
        Logger[agent.log / error.log]
    end

    WebUI --> REST
    WebUI --> WS
    REST --> UploadSvc
    WS --> StreamSvc
    UploadSvc --> TransParser
    UploadSvc --> MinutesSvc
    MinutesSvc --> StreamSvc
    TransParser --> MinutesSvc
    MinutesSvc --> Pre --> Cls --> Ext --> Merge --> Val
    Ext --> LLM
    Cls --> LLM
    UploadSvc --> Storage
```

端到端数据流与时序见 [api-spec.md §1](api-spec.md#1-端到端时序)；前端消费方式见 [ui-spec.md](ui-spec.md)。

### 1.2 模块职责

| 模块 | 职责 |
| --- | --- |
| Vue 前端 | 见 [ui-spec.md](ui-spec.md) |
| REST API | 见 [api-spec.md §2](api-spec.md#2-rest-api) |
| WebSocket | 见 [api-spec.md §3](api-spec.md#3-websocket) |
| `MinutesService` | 应用层：协调解析与 Pipeline、`extract_minutes()`、`TaskManager`、WS 推送 |
| `app/agent/` | 会议纪要提取 workflow 领域层；详见 [pipeline-design.md](pipeline-design.md) |
| `TaskManager` | 内存：运行时 `TaskStatus`、进度、可选完成态缓存；进程重启后丢失 |
| LLM | 接口 + Mock；生产接 OpenAI 兼容 API |
| `logger.py` | Pipeline 节点日志与错误落盘（`{LOG_DIR}/agent.log`、`error.log`） |

### 1.3 MVP 部署视图

```mermaid
flowchart LR
    Browser --> FE[Vue dist :5173]
    Browser --> BE[FastAPI :8000]
    BE --> FS[UPLOAD_DIR]
    BE --> Logs[LOG_DIR]
    BE --> OpenAI[OpenAI API]
```

Docker 部署时 `./data` → `/data`（含 `uploads/`）、`./log` → `/log`（`agent.log`、`error.log`）。

### 1.4 术语与标识符

| 术语 / 标识符 | 说明 |
| --- | --- |
| 会议纪要提取 workflow | 后端从转写文本生成结构化纪要的处理链路；OpenAI API + multi-agent 编排（文档术语，不写进类名） |
| `extract_minutes()` | 领域编排入口，位于 `app/agent/__init__.py`；串联 classify → extract → merge_and_validate |
| `extract_meeting_minutes()` | 统一 JSON 提取，位于 `app/agent/extractors.py`；短文本单次 LLM，长文本 Map-Reduce（map 逐块 → 合并去重 → final extract） |
| `MinutesService` | 应用服务，位于 `app/services/minutes_service.py`；协调 pipeline 与 WS 推送 |
| `TaskManager` | 内存任务状态表，位于 `app/services/task_manager.py`；管运行时进度与可选完成态缓存，不持久化至 DB |
| `progress_sync` | 会议场景类型：项目进度例会 |
| `tech_review` | 会议场景类型：技术评审会 |
| `general` | 会议场景类型：通用兜底（低置信度或未识别时） |
| `software_dev` | 行业领域标识：软件开发 |
| `SceneProvider` | 场景 Prompt 配置模块；见 `app/agent_presets/scene_configs.py` |
| `IndustryProvider` | 行业词表扩展模块；见 `app/agent_presets/industry_terms/`（`get_prompt_addon()`） |
| `OutputProfile` | 场景输出校验规则；见 `app/agent_presets/output_profile/` |
| `get_scene_prompt()` | 从 `app/agent_presets/prompts/*.md` 加载场景 Prompt（importlib.resources） |
| `normalize_deadline` | 待办 deadline 规范化；见 `app/agent/normalize_deadline.py` |
| `llm_delta` | WS 流式 LLM 增量推送辅助；见 `app/services/llm_client.py` 的 `build_llm_delta()` |
| `MeetingMinutes` | 结构化纪要 JSON schema；字段定义见 [api-spec.md §4](api-spec.md#4-数据-schema) |
| `partial_*` | WebSocket 增量字段推送事件；extract 阶段为单 JSON 解析后的伪 partial（契约不变）；见 [api-spec.md §3](api-spec.md#3-websocket) |
| `classified_scene` | WebSocket 场景分类结果事件；见 [api-spec.md §3](api-spec.md#3-websocket) |
| `original_content` | 数据可追溯字段；结构化实体指向原文片段 |
| `MockLLM` | 测试替身（test double）；pytest 环境替代 OpenAI 调用 |

---

## 2. 数据存储

MVP 采用 **纯内存存储**（无数据库）：

| 存储 | 内容 | 生命周期 |
| --- | --- | --- |
| **内存**（`TaskManager`） | `meeting_id` → `TaskStatus`、进度、WS 回调上下文；可选缓存已完成 `minutes` | 进程内；重启丢失 |
| **前端本地 state** | `complete` 事件中的完整 `MeetingMinutes`；导出 JSON 数据源 | 当前浏览器会话；刷新丢失 |
| **文件系统** `UPLOAD_DIR` | 上传转写（默认 `backend/uploads/`；Docker 为 `/data/uploads`） | 持久；需定期清理 |
| **文件系统** `LOG_DIR` | `agent.log`、`error.log` | 持久 |

交付路径：workflow 运行中更新内存进度 → `extract_minutes()` 完成 → `TaskManager` 标记完成 → WS 推送 `complete`（含全量纪要）→ 前端本地持有。

> MVP 不引入 MongoDB / PostgreSQL。选型背景见 [ADR-001](logs/adr/001-storage-mongodb-vs-postgresql.md)（**MVP 暂不落地 DB，二期按需接入**）。

领域模型（`MeetingMinutes` 及子模型）完整 Schema 见 [api-spec.md §4](api-spec.md#4-数据-schema)。

### 2.1 TaskManager 与 MinutesService 编排

REST 上传仅创建任务并落盘文件；**Pipeline 在 WebSocket 首次连接时启动**，由 `MinutesService` 协调解析、`extract_minutes()` 与 WS 推送。

#### TaskStatus 字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `meeting_id` | `str` | REST 返回的任务标识 |
| `file_path` | `str` | 上传文件在 `UPLOAD_DIR` 下的路径 |
| `file_type` | `Literal["document"]` | 转写文档；经 `parse_transcript` 读取原文 |
| `scene` | `str \| None` | 用户指定场景（`progress_sync` / `tech_review` / `general`）；`None` 表示自动识别 |
| `state` | `TaskState`（`pending` / `running` / `complete` / `error`） | 任务生命周期 |
| `progress` | `int` | 当前进度百分比（0–100） |
| `minutes` | `MeetingMinutes \| None` | 完成态缓存，供重复 WS 重放 |
| `error` | `dict[str, str] \| None` | 失败时 `{code, message}` |
| `ws_callbacks` | `list[ProgressCallback]` | WS 进度推送回调列表 |

#### 时序与防重复

1. `POST /api/meetings/upload` → `TaskManager.create()` → `state=pending`，**不**启动 pipeline
2. 客户端连接 `WebSocket /ws/meetings/{meeting_id}`
3. 首连且 `state=pending` → `asyncio.create_task` 启动 pipeline，**加锁**将 `state` 置为 `running`
4. pipeline 完成 → `state=complete` 并 WS 推送 `complete`；失败 → `state=error` 并推送 `error`

**重复 WebSocket 连接**（同一 `meeting_id`）：

| 当前 `state` | 行为 |
| --- | --- |
| `running` | 拒绝第二连接（关闭 WS 或推送 `error`，不启动第二个 pipeline） |
| `complete` | 不重跑 pipeline；重放 `complete`（及可选的已缓存 `minutes`） |
| `error` | 推送 `error` 或拒绝；MVP 不要求自动重试，用户重新上传 |
| `pending` | 仅首个连接触发 pipeline（锁保证单次） |

`TaskManager` 公开方法：`create` / `get` / `try_start_pipeline`（锁 + 状态迁移）/ `mark_complete` / `mark_error` / `register_ws_callback` / `emit_progress`。

---

## 3. 技术栈（方案 A）

| 类别 | 选型 |
| --- | --- |
| 前端 | 见 [ui-spec.md §6](ui-spec.md#6-技术栈与依赖) |
| WS 客户端 | 见 [ui-spec.md §6](ui-spec.md#6-技术栈与依赖) |
| 后端 | FastAPI + Uvicorn |
| 通信 | 见 [api-spec.md](api-spec.md) |
| 纪要提取 workflow | OpenAI API + 顺序 workflow 编排（`backend/app/agent/`）；详见 [pipeline-design.md](pipeline-design.md) |
| 校验 | Pydantic v2 |
| LLM | openai SDK；测试 `LLM_PROVIDER=mock` 启用 MockLLM |
| 测试 | pytest + httpx + pytest-asyncio |

> 流式 vs 同步方案对比见 [ADR-002](logs/adr/002-mvp-tech-stack-scheme-a.md)。

---

## 4. MVP 范围与预留接口（1–2 天）

### 4.1 必须实现（P0）

| 模块 | 范围 |
| --- | --- |
| 前端 | 见 [ui-spec.md §7](ui-spec.md#7-mvp-范围p0) |
| 后端 | REST 上传、WS 流式推送、会议纪要提取 workflow 主链路 |
| 纪要提取 workflow | 预处理 → 场景分类 → **`extract_meeting_minutes` 统一 JSON 提取**（典型 2 次 LLM：classify + extract；长文本 Map-Reduce）→ 分层校验（结构 + 规则语义 + 可选 LLM 语义）与字段级重试；详见 [pipeline-design.md](pipeline-design.md) |
| 会议场景类型 | MVP：`progress_sync` / `tech_review` / `general`（见 plan-final Task 01） |
| 行业领域 | **仅实现 `software_dev`（软件开发）** |
| 测试 | 3 份 mock 转写 + pytest 基础用例 |

### 4.2 预留接口（Stub，不实现细节）

**已实现（MVP 范围内）**

| 模块 | 路径 | 行为 |
| --- | --- | --- |
| `IndustryProvider` | `app/agent_presets/industry_terms/__init__.py` 的 `get_prompt_addon()` | 仅 `software_dev` 返回术语/角色词表；其他 industry 抛 `NotImplementedError` |

**Stub / 扩展点**

| 模块 | 接口 | MVP 行为 |
| --- | --- | --- |
| `FormalityAdapter` | `adjust_prompt(formality)` | 返回原 Prompt，注释预留；代码中尚未引入 |
| `ChunkSummarizer` | `summarize_chunks(text)` | **已由 Map-Reduce 替代**（`app/agent/extractors.py`：map 并行 → reduce dedup）；保留为二期「预摘要」扩展点 |
| `TranscriptParser` | `parse_transcript(path)` | `.txt` / `.srt` 原样读取 UTF-8 文本；SRT 时间轴在 `preprocess_transcript` 剥离（详见 [api-spec.md §8.1](api-spec.md#81-转写文档解析)） |
| `TranscriptParser`（预留） | `.json` / `.vtt` | MVP 不实现；二期按同接口扩展 |
| `NLIValidator` | `verify_original_content(text, original_content)` | 仅子串包含检查；代码中尚未引入 |
| 其他行业 | `medical / legal / ...` | 文档说明：复制 `software_dev` 模板接入 |

转写文档经 `parse_transcript` → `preprocess_transcript`（SRT 剥离时间轴）→ Pipeline。

### 4.3 开发行业（software_dev）内置内容

- **术语**：阻塞项、联调、上线、回滚、PR、Review、sprint、站会
- **角色词表**：产品经理、前端、后端、测试、运维、架构师
- **待办模式**：识别「谁 + 什么时候 + 做什么」

其他行业按同一 `IndustryProvider` 接口新增词表与 Prompt 片段即可，无需改 workflow 主链路。

### 4.4 1–2 天排期

| 时间 | 任务 |
| --- | --- |
| **Day 1 上午** | 项目骨架（§6 目录）、`models/domain.py` + `pipeline/preprocess_transcript.py` + `classify_scene.py` |
| **Day 1 下午** | `agent/extractors.py`（`extract_meeting_minutes`）+ `extract_minutes()` + `merge_and_validate.py` |
| **Day 1 晚上** | FastAPI REST 上传 + WebSocket + `MinutesService` / `TaskManager` |
| **Day 2 上午** | Vue `MeetingView.vue`（UploadPanel + ResultPanel + `useMeetingStream`） |
| **Day 2 下午** | `data/mock_transcripts/`、pytest、README |

---

## 5. 依赖与环境变量

### 5.1 后端依赖

```
fastapi
uvicorn[standard]
python-multipart
pydantic>=2.0
openai>=1.0
httpx
websockets
pytest
pytest-asyncio
```

REST/WS 路径、环境变量与上传限制见 [api-spec.md §2、§6](api-spec.md#2-rest-api)。

**architecture 级环境变量摘要**（完整说明见 [api-spec.md](api-spec.md)；默认值见 `app/config.py`）：

| 变量 | 用途 |
| --- | --- |
| `DATA_DIR` | 数据根目录（默认项目根 `data/`；Docker 为 `/data`） |
| `UPLOAD_DIR` | 上传转写目录（默认 `backend/uploads/`；Docker 为 `/data/uploads`） |
| `LOG_DIR` | 日志目录（默认项目根 `log/`；Docker 为 `/log`） |
| `INDUSTRY` | 行业领域标识（默认 `software_dev`） |
| `MAX_VALIDATION_RETRIES` | 校验失败字段级重试上限 |
| `ENABLE_LLM_SEMANTIC_VALIDATION` | 是否启用 LLM 语义校验 |
| `CHUNK_*` / `LLM_CONTEXT_WINDOW` | 长文本分块参数（`get_chunk_max_chars()`） |

---

## 6. 项目目录结构

> Task 04 Web 应用实现规格。**以本节为准**；[plan-final.md §4.2](plan/plan-final.md#42-项目结构) 中旧版双页结构与 `meetingmind/` 包名已废弃。纪要提取 workflow 代码位于 `backend/app/agent/`（文档中仍称 Pipeline / workflow；旧路径 `app/pipeline/`、`app/profiles/` 已分别更名为 `app/agent/`、`app/agent_presets/`）。

### 6.1 目录树

```
MeetingMind-AI/
├── frontend/                              # 见 ui-spec.md §8
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── src/
│   │   ├── components/
│   │   │   ├── upload/                    # UploadPanel, DocUploadTab
│   │   │   └── result/                    # ResultPanel, Summary* 视图组件
│   │   ├── composables/                   # useMeetingStream, useWorkingMinutes
│   │   ├── services/meetingApi.ts
│   │   ├── utils/                         # exportMinutes, minutesToMarkdown, ...
│   │   ├── types/meeting.ts
│   │   └── views/MeetingView.vue
│   └── vite.config.ts
│
├── backend/
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py                        # FastAPI 入口
│   │   ├── config.py                      # 环境变量、上传限制、模型名
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── meetings.py            # POST upload、GET health
│   │   │       └── ws_meetings.py         # WS /ws/meetings/{meeting_id}
│   │   ├── models/
│   │   │   ├── meeting_minutes.py         # Participant, MeetingMinutes, ...
│   │   │   ├── request.py                 # Upload 表单、scene 可选参数
│   │   │   └── task.py                    # TaskStatus, ProgressMessage
│   │   ├── services/
│   │   │   ├── upload_service.py          # 上传校验 + 文件存储
│   │   │   ├── task_manager.py            # 内存运行时状态（单例 task_manager）
│   │   │   ├── minutes_service.py         # 协调 agent workflow + WS 推送
│   │   │   ├── transcript_parser.py       # .txt / .srt 原样读取
│   │   │   ├── llm_client.py              # MockLLM + OpenAI 兼容客户端
│   │   │   └── logger.py                  # Pipeline 节点日志与错误落盘
│   │   ├── agent/                         # 纪要提取 workflow；见 pipeline-design.md
│   │   │   ├── __init__.py                # extract_minutes() 编排入口
│   │   │   ├── preprocess_transcript.py
│   │   │   ├── classify_scene.py
│   │   │   ├── extractors.py              # extract_meeting_minutes 统一 JSON 提取
│   │   │   ├── merge_and_validate.py
│   │   │   ├── normalize_deadline.py      # 待办 deadline 规范化
│   │   │   └── validators/               # 分层校验
│   │   │       ├── structural.py
│   │   │       ├── semantic_rules.py
│   │   │       ├── semantic_llm.py
│   │   │       ├── validation_issue.py
│   │   │       └── text_utils.py
│   │   └── agent_presets/
│   │       ├── scene_configs.py           # SceneConfig dict + get_scene_config()
│   │       ├── prompts/                   # *.md 由 importlib.resources 加载
│   │       │   ├── progress_sync.md
│   │       │   ├── tech_review.md
│   │       │   ├── general.md
│   │       │   ├── field_isolation.md
│   │       │   ├── reduce_dedup.md
│   │       │   └── deadline_rules.md
│   │       ├── output_profile/            # OutputProfile 场景校验规则
│   │       └── industry_terms/            # 行业词表
│   │           └── software_dev.py
│   ├── tests/
│   │   ├── conftest.py                    # pytest 公共 fixture
│   │   ├── test_api.py                    # REST + WS 集成
│   │   ├── test_pipeline.py               # extract_minutes() 端到端（MockLLM）
│   │   ├── test_preprocess_srt.py         # SRT 解析与 preprocess 分块
│   │   ├── test_match_rules.py            # 场景关键词规则匹配
│   │   ├── test_merge_validate.py         # merge_and_validate 分层校验
│   │   ├── test_normalize_deadline.py     # deadline 规范化
│   │   ├── test_chunk_config.py           # 长文本分块配置
│   │   ├── test_scene_prompts.py          # prompts/*.md 加载
│   │   └── test_error_log.py              # logger 错误落盘
│   ├── pytest.ini
│   ├── uploads/                           # gitignore
│   └── requirements.txt
│
├── data/
│   ├── mock_transcripts/                  # PRD §5 验收数据集
│   │   ├── progress_sync.txt
│   │   ├── tech_review.txt
│   │   ├── general_mixed.txt
│   │   └── project.srt                    # SRT 预处理与分块用例
│   └── uploads/                           # Docker 挂载上传目录（本地 dev 默认 backend/uploads/）
│
├── log/                                   # agent.log, error.log（gitignore）
│
├── docs/                                  # 产品/架构/API/Pipeline 文档与 ADR
├── .env.example
├── docker-compose.yml                     # FE + BE（无 MongoDB）
└── README.md
```

前端完整目录树见 [ui-spec.md §8](ui-spec.md#8-目录结构)。

### 6.2 后端模块映射

| architecture 模块 | 路径 |
| --- | --- |
| REST 上传 / health | `app/api/routes/meetings.py` |
| WebSocket | `app/api/routes/ws_meetings.py` |
| `UploadSvc` | `app/services/upload_service.py` |
| `TranscriptParser` | `app/services/transcript_parser.py` |
| `MinutesSvc` | `app/services/minutes_service.py` |
| 运行时任务状态 | `app/services/task_manager.py` |
| `extract_minutes()` | `app/agent/__init__.py` |
| Preprocessor | `app/agent/preprocess_transcript.py` |
| SceneClassifier | `app/agent/classify_scene.py` |
| `extract_meeting_minutes()` | `app/agent/extractors.py` |
| Merger + Validator | `app/agent/merge_and_validate.py` + `app/agent/validators/`（分层校验；失败时 `extract_fields` 字段级重试，最多 `MAX_VALIDATION_RETRIES` 轮） |
| Prompt 模板 | `app/agent_presets/prompts/` + `get_scene_prompt()` |
| `OutputProfile` / 场景校验规则 | `app/agent_presets/output_profile/` |
| `SceneProvider` | `app/agent_presets/scene_configs.py` |
| `get_prompt_addon()` | `app/agent_presets/industry_terms/__init__.py` |
| Deadline 规范化 | `app/agent/normalize_deadline.py` |
| 日志 | `app/services/logger.py` → `{LOG_DIR}/agent.log`、`error.log` |
| LLM | `app/services/llm_client.py` |
| 领域模型 | `app/models/meeting_minutes.py` |

### 6.3 Mock 数据与测试

| 路径 | 用途 |
| --- | --- |
| `data/mock_transcripts/progress_sync.txt` | 项目进度例会；验收 todo_list、阻塞点 |
| `data/mock_transcripts/tech_review.txt` | 技术评审会；验收 decisions 非空 |
| `data/mock_transcripts/general_mixed.txt` | 边界样例；验收低置信回退 `general` |
| `data/mock_transcripts/project.srt` | SRT 时间轴剥离、utterance 分块 |
| `backend/tests/test_api.py` | REST + WS 集成 |
| `backend/tests/test_pipeline.py` | `extract_minutes()` 端到端（MockLLM） |
| `backend/tests/test_preprocess_srt.py` | `preprocess_transcript` / SRT 解析 |
| `backend/tests/test_match_rules.py` | `classify_scene` 关键词规则优先级 |
| `backend/tests/test_merge_validate.py` | `merge_and_validate` 分层校验与字段级重试 |
| `backend/tests/test_normalize_deadline.py` | `normalize_deadline` 待办日期规范化 |
| `backend/tests/test_chunk_config.py` | `get_chunk_max_chars()` 分块参数 |
| `backend/tests/test_scene_prompts.py` | `get_scene_prompt()` prompts/*.md 加载 |
| `backend/tests/test_error_log.py` | `logger.py` 错误落盘 |

`MockLLM` 仅在 pytest 环境启用（`LLM_PROVIDER=mock`）。MockLLM 契约见 [pipeline-design.md §8](pipeline-design.md#8-测试契约--mockllm)。

---

## 7. 安全与约束

- API Key 环境变量注入
- 上传白名单与大小分层校验、WS 归属校验、错误码：详见 [api-spec.md §5、§8](api-spec.md#5-错误码)
- 上传目录定期清理

---

## 8. 文档索引

| 文档 | 内容 |
| --- | --- |
| [prd.md](prd.md) | 产品需求、业务流程、页面交互、验收标准、MVP 边界、Out of Scope |
| architecture.md（本文） | 系统分层、存储策略、技术栈概览、后端目录、安全摘要 |
| [ui-spec.md](ui-spec.md) | Vue 组件树、布局、useMeetingStream 状态机、前端依赖与目录 |
| [api-spec.md](api-spec.md) | REST/WS 契约、JSON Schema、错误码、环境变量 |
| [pipeline-design.md](pipeline-design.md) | extract_minutes 四阶段、Prompt/校验/进度/MockLLM |
| [plan/plan-final.md](plan/plan-final.md) | 决策总参考与方案融合（编码时不加载） |
| [adr/README.md](logs/adr/README.md) | 架构决策日志（选型背景与方案对比，人工追溯用） |
| [VIBECODING.md](../VIBECODING.md) | AI 编码文档索引 |

**引用原则：**

- 产品交互验收 → prd.md
- 前端实现 → ui-spec.md
- 接口契约 → api-spec.md（Schema 权威）
- Pipeline 实现 → pipeline-design.md
- 系统架构/目录/存储 → architecture.md
