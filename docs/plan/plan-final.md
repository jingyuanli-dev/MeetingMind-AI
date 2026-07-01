# MeetingMind-AI V2 总方案（三方案融合版 · 修订）

> **AI 编码请读 [`docs/prd.md`](../prd.md) + [`docs/architecture.md`](../architecture.md)。** 本文档为上述两文档的决策总参考，含 Task 01–03 分析、方案对比与融合过程，编码时不加载。
>
> 技术选型与顶层架构详见 [`docs/architecture.md`](../architecture.md)。方案融合决策见 [ADR-003](../logs/adr/003-plan-fusion-strategy.md)。

---

## 修订说明

| 修订点 | 变更 |
| --- | --- |
| Demo 定位 | Mock 数据 / MockLLM **仅用于自动化测试** |
| 场景分析 | 「会议类型」统一为 **会议场景类型**（scene type）；Task 01 保留四类问题分析 |
| 应用形态 | 前后端分离 **Web 应用**，上传音频或转写文本，**WebSocket 流式**展示纪要 |
| 前端 | **Vue 3**（不用 React） |
| 数据库 | **MongoDB**（见 [ADR-001](../logs/adr/001-storage-mongodb-vs-postgresql.md)） |
| 纪要提取 | **会议纪要提取 workflow**（OpenAI API + multi-agent 编排） |
| 工期 | **1–2 天 MVP**，细节预留接口；行业领域仅实现 **软件开发** |
| 会议场景 MVP | Task 01 保留四类 **问题分析**；MVP 仅实现 **progress_sync + tech_review + general**，其余预留 `SceneProvider` |

---

## 总方案目标

将 V1「单次 LLM + 通用 Prompt → JSON」升级为：

**场景分类路由 · 会议纪要提取 workflow · multi-agent 分块提取 · 数据可追溯 · Pydantic schema validation · WebSocket 流式交付**

```mermaid
flowchart TB
    subgraph web [Web应用 Vue3]
        Upload[上传音频或转写文本]
        WS[WebSocket接收流式事件]
        UI[增量渲染结构化纪要]
    end

    subgraph backend [后端 FastAPI]
        ASR[OpenAI Whisper API]
        Stage1[步骤1 预处理]
        Stage2[步骤2 场景分类与Prompt路由]
        Stage3[步骤3 multi-agent分块提取]
        Stage4[步骤4 合并校验与输出]
        Mongo[(MongoDB)]
    end

    Upload -->|REST| ASR
    ASR --> Stage1
    Upload -->|文本跳过ASR| Stage1
    Stage1 --> Stage2 --> Stage3 --> Stage4
    Stage4 -->|WS stream| WS
    Stage4 --> Mongo
    WS --> UI
```

---

## Task 01：需求场景分析（融合版）

### 1.1 四维度分析框架

| 维度 | 分析举例 | V1 问题 |
| --- | --- | --- |
| **会议场景类型** | 站会、决策评审、头脑风暴、跨部门协调 | 一套 Prompt 无法适配不同输出侧重 |
| **会议长度** | 15 min vs 2 h | 超窗截断；Lost in the Middle |
| **正式程度** | 董事会 vs 白板讨论 | 口语/打断导致摘要混乱（MVP 预留接口） |
| **行业领域** | 医疗、法律、**软件开发** | 术语误译；特殊待办遗漏（**MVP 仅软件开发**） |

### 1.2 跨维度共性问题

- 多说话人混淆、低质量转写、长会议超上下文

### 1.3 会议场景类型（可扩展范围）

#### 问题分析样例（Task 01 文档产出，不限于 MVP 实现）

| 场景 | V1 易出问题 | V2 机制 |
| --- | --- | --- |
| **项目进度例会** `progress_sync` | 待办与要点混淆 | action_items + 阻塞点 |
| **技术评审会** `tech_review` | 过程/结论不分 | decisions 必填；区分提议 vs 已定 |
| **头脑风暴** `brainstorm` | 强行产出决策 | key_points 为主 |
| **跨部门协调** `cross_team` | 角色/截止时间错误 | owner + deadline 强约束 |

#### MVP 实现范围

| 场景 ID | 状态 | 说明 |
| --- | --- | --- |
| `progress_sync` | **MVP 实现** | 项目进度例会专用 Prompt + 输出模板 A（强调 action_items、阻塞点） |
| `tech_review` | **MVP 实现** | 技术评审会专用 Prompt + 输出模板 B（decisions 必填） |
| `general` | **MVP 实现** | 兜底：平衡型 Prompt + 默认输出模板 |
| `brainstorm` / `cross_team` | **预留** | 按 `SceneProvider` 同一模板接入，不实现识别与路由 |

### 1.4 行业领域（MVP 范围）

| 行业 ID | 状态 | 说明 |
| --- | --- | --- |
| `software_dev` | **MVP 实现** | 开发术语、研发角色词表、阻塞项等待办模式 |
| `medical / legal / ...` | **预留接口** | 按 `software_dev` 同一 `IndustryProvider` 模板接入 |

---

## Task 02：V1 架构诊断（融合版）

V1 根因：**将所有复杂度压缩进一次 LLM 调用，把概率性输出当确定性 API**。

| # | 局限 | 说明 |
| --- | --- | --- |
| 1 | 单点失败 | 4 类异构抽取互相干扰 |
| 2 | 无会议场景类型适配 | 四类场景输出质量波动大 |
| 3 | 上下文瓶颈 | 长会截断 |
| 4 | 无结构化约束 | 裸 json.loads |
| 5 | 过程与结果不分 | 临时观点与决策混淆 |
| 6 | 信息不可信 | 无 original_content |
| 7 | 不可观测 | 无中间输出 |
| 8 | 无产品入口 | 缺少上传→纪要链路 |
| 9 | 无流式体验 | 长 workflow 只能干等全量结果 |

---

## Task 03：V2 改进方案（融合版）

> **路径与目录以 [`architecture.md` §6](../architecture.md#6-项目目录结构) 为准**；下文若出现已 supersede 的旧包名，编码时一律按 `backend/app/pipeline/` + `backend/app/profiles/scene/` + `backend/app/profiles/industry/` 实现。

### 3.1 会议纪要提取 workflow

编排方式：OpenAI 原生 API + multi-agent 顺序编排。实现位于 `backend/app/pipeline/`（编排入口 `extract_minutes.py`）；场景/行业模板位于 `backend/app/profiles/scene/` 与 `backend/app/profiles/industry/`。

**步骤 1 — 预处理**：清洗、说话人解析、长文本分块（超长 MVP 截断 + 接口预留）

**步骤 2 — 场景分类与 Prompt 路由**

- 标签：`progress_sync | tech_review | general`（MVP）；`brainstorm` / `cross_team` 等预留于 `SceneProvider`，不实现分类
- 路由：`SceneProvider.get_scene_config(scene_id)` → 返回 `SceneConfig`（含 Prompt 片段与 `OutputProfile`）；未知 ID 或低置信度 → `general`
- 分类策略：规则/关键词优先；可选 LLM 轻量二分类 + confidence；低于阈值回退 `general`；上传页可选用户指定场景（跳过自动识别）
- WS 推送 `classified_scene` + `confidence`，便于调试
- 行业：`IndustryProvider.get_prompt_addon("software_dev")`
- 正式度：`FormalityAdapter` 接口预留

```mermaid
flowchart TB
    Upload[上传转写] --> Pre[预处理]
    Pre --> Cls[场景识别]
    Cls -->|高置信| SceneRoute[SceneProvider.get_scene_config]
    Cls -->|低置信或未识别| General[general 配置]
    SceneRoute --> Ext[结构化提取 Agent]
    General --> Ext
    Industry[IndustryProvider.software_dev] --> Ext
```

#### SceneProvider 与场景化输出（MVP 设计）

对外 API / MongoDB 仍统一为 `MeetingMinutes`；场景差异体现在 Prompt 片段、提取 Agent 权重提示与 Validator 规则。

```python
# 概念示意 — 实现时放 app/profiles/scene/base.py
class OutputProfile(BaseModel):
    require_decisions: bool = False
    min_action_items: int = 0
    emphasize_blockers: bool = False
    decision_status_distinction: bool = False  # 提议 vs 已定

class SceneConfig(BaseModel):
    scene_id: str
    prompt_template: str
    output_profile: OutputProfile

class SceneProvider:
    def get_scene_config(self, scene_id: str) -> SceneConfig:
        ...  # 未知 ID → general 兜底配置
```

| 场景 ID | `OutputProfile` 要点 |
| --- | --- |
| `progress_sync` | `emphasize_blockers=True`，`min_action_items≥1`；`require_decisions=False` |
| `tech_review` | `require_decisions=True`，`decision_status_distinction=True` |
| `general` | 各字段默认，平衡型校验 |

后续新场景仅需新增 `SceneConfig` + Prompt 文件；若需额外字段可通过 `metadata.scene_extensions` 扩展，主 Schema 保持稳定。

**步骤 3 — multi-agent 分块结构化提取**（MVP 可串行，完成后逐块 WS 推送）

| 提取 Agent | 关键约束 |
| --- | --- |
| participants | name, role, confidence, original_content |
| discussion | topic, point, speaker, original_content |
| action_items | owner 对齐；status=tentative |
| decisions | 提议 vs 已定 |

**步骤 4 — 合并与 schema 校验**：对齐、Pydantic schema validation、original_content 子串抽检、重试 1 次 → 存 MongoDB → WS `complete`

### 3.2 统一数据模型

```python
class Participant(BaseModel):
    name: str
    role: str | None = None
    confidence: float = 1.0
    original_content: str | None = None

class DiscussionPoint(BaseModel):
    topic: str | None = None
    point: str
    speaker: str | None = None
    original_content: str | None = None

class ActionItem(BaseModel):
    description: str
    owner: str | None = None
    due_date: str | None = None
    status: Literal["confirmed", "tentative"] = "tentative"
    original_content: str | None = None

class Decision(BaseModel):
    decision: str
    proposer: str | None = None
    original_content: str | None = None

class MeetingMinutes(BaseModel):
    title: str | None = None
    meeting_type: str
    industry: str = "software_dev"
    participants: list[Participant]
    key_points: list[DiscussionPoint]
    action_items: list[ActionItem]
    decisions: list[Decision]
    metadata: dict
```

### 3.3 V1 vs V2

| 维度 | V1 | V2 |
| --- | --- | --- |
| 会议场景类型 | 单一 Prompt | `progress_sync` / `tech_review` 差异化模板 + `general` 兜底（`SceneProvider` 可扩展） |
| 行业 | 无 | 开发行业实现 + 接口预留 |
| 交付 | 脚本 | Vue Web + **WebSocket 流式** |
| 存储 | 无 | MongoDB 文档 |
| 验证 | 无 | Mock 数据 + pytest |

---

## Task 04：Web 应用实现

### 4.1 交互流程

1. 用户在上传页选择 **音频** 或 **转写文本** 文件
2. `POST /api/meetings/upload` → 获得 `meeting_id`
3. 前端建立 `WebSocket /ws/meetings/{id}`
4. 后端会议纪要提取 workflow 每完成一步/一字段块，推送 WS 事件
5. 前端增量渲染四块纪要；收到 `complete` 后可导出 JSON

```mermaid
sequenceDiagram
    participant User
    participant FE as VueFrontend
    participant REST as REST_API
    participant WS as WebSocket
    participant Pipe as MinutesWorkflow
    participant Mongo as MongoDB

    User->>FE: 上传文件
    FE->>REST: POST upload
    REST-->>FE: meeting_id
    FE->>WS: connect
    WS->>Pipe: run
    loop stream
        Pipe-->>WS: partial events
        WS-->>FE: stage / partial_*
        FE-->>User: 增量渲染
    end
    Pipe->>Mongo: save
    WS-->>FE: complete
```

> 技术栈：**方案 A（Vue 3 + FastAPI + WebSocket + MongoDB）**，详见 [architecture.md](../architecture.md) §3。

### 4.2 项目结构

> **已废弃**：以下结构为 Task 04 初稿。**编码以 [`architecture.md` §6](../architecture.md#6-项目目录结构) 为准**（单页 `MeetingView.vue`、`backend/app/pipeline/`、混合存储等）。

```
MeetingMind-AI/
├── frontend/                       # Vue 3 + Vite
│   └── src/
│       ├── pages/Upload.vue
│       ├── pages/Minutes.vue       # WS 流式渲染
│       └── composables/useMeetingStream.ts
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/meetings.py  # REST 上传
│   │   ├── api/ws/meetings.py      # WebSocket
│   │   ├── db/mongo.py
│   │   └── services/
│   └── meetingmind/
│       ├── pipeline.py
│       ├── industry/               # software_dev + 接口预留
│       ├── scenes/                 # SceneProvider + progress_sync / tech_review / general
│       ├── extractors/
│       └── llm/
├── data/mock_transcripts/          # 2 专项 + 1 general 边界样例，测试用
└── tests/
```

### 4.3 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/meetings/upload` | 上传文件，返回 `meeting_id` |
| WS | `/ws/meetings/{id}` | 流式事件 |
| GET | `/api/meetings/{id}` | 读取 MongoDB 中的纪要 |
| GET | `/api/health` | 健康检查 |

### 4.4 前端页面

> **已 supersede**：MVP 为单页 `MeetingView.vue`（见 [architecture.md §1.6](../architecture.md#16-前端布局)），无页面跳转。

- **单页左右分栏**（`MeetingView.vue`）：左侧 `UploadPanel` 拖拽上传；提交后**不跳转**，右侧 `ResultPanel` 自动连 WS
- **右侧结果区**：四块卡片随 `partial_*` 事件增量填充；进度条显示当前 stage

### 4.5 Mock 数据（仅测试）

- **3 份** mock 转写（P0）：
  - `progress_sync.txt` — 项目进度例会专项样例
  - `tech_review.txt` — 技术评审会专项样例
  - `general_mixed.txt` — 混合/边界会议，验证低置信度回退 `general`
- `brainstorm` / `cross_team` 等预留场景暂不配 mock，二期按 `SceneProvider` 模板新增
- MockLLM / **MockASR** 仅在 pytest 环境启用（`ASR_PROVIDER=mock`）

### 4.6 ASR 语音转写

| 项 | 方案 |
| --- | --- |
| **生产默认** | OpenAI Whisper API（`whisper-1`） |
| **测试** | `MockASR`（`ASR_PROVIDER=mock`） |
| **SDK** | 与 LLM 共用 `openai` Python SDK、`OPENAI_API_KEY` |
| **语言** | 默认 `zh`（开发行业中文会议） |
| **输出** | 纯文本；`verbose_json` 含 segments 时间戳 |
| **限制** | 无说话人分离；单文件 ≤25MB |

选型背景见 [ADR-002 附录](../logs/adr/002-mvp-tech-stack-scheme-a.md#附录asr-语音转写选型)。

---

## Task 05：后续优化（超出 MVP）

- Golden set 评估、长文本 Map-Reduce、json_repair
- 其他行业领域按 `IndustryProvider` 模板接入
- 其他会议场景类型（`brainstorm`、`cross_team` 等）按 `SceneProvider` 模板接入
- 正式度维度实现、NLI 事实校验
- Jira/飞书、RAG 历史纪要、多模态 OCR
- 若需复杂 SQL 报表，评估 PostgreSQL 或 PG 同步

---

## MVP 实现顺序（1–2 天）

| 步骤 | 内容 | 优先级 |
| --- | --- | --- |
| 1 | `app/pipeline/` 核心 workflow + `app/profiles/industry/` software_dev 行业模块 | P0 |
| 2 | FastAPI REST 上传 + WebSocket 流式推送 | P0 |
| 3 | MongoDB 存储 | P0 |
| 4 | Vue 单页 `MeetingView.vue`（`UploadPanel` + `ResultPanel` 流式渲染） | P0 |
| 5 | 3 份 mock 转写（2 专项 + 1 general 边界）+ pytest | P0 |
| 6 | Task 01–03 精简文档 + README | P1 |
| 7 | OpenAI Whisper ASR + OpenAI LLM（`ASR_PROVIDER=openai`） | P0 |
| 8 | 正式度/其他行业/长文本摘要/faster-whisper | 接口预留 |

---

## 依赖摘要

见 [`docs/architecture.md`](../architecture.md) §5。
