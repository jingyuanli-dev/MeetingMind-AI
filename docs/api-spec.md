# MeetingMind-AI 接口契约

> **REST / WebSocket / JSON Schema 的权威来源。** 系统架构见 [`architecture.md`](architecture.md)；前端消费方式见 [`ui-spec.md`](ui-spec.md)；Pipeline 进度回调见 [`pipeline-design.md`](pipeline-design.md)。

---

## 1. 端到端时序

```mermaid
sequenceDiagram
    participant User
    participant FE as VueFrontend
    participant REST as FastAPI_REST
    participant WS as FastAPI_WebSocket
    participant Svc as MinutesService
    participant TaskMgr as TaskManager_memory
    participant Pipe as extract_minutes

    User->>FE: 切换 Tab 并选择文件（语音/文档）
    FE->>REST: POST /api/meetings/upload
    REST->>TaskMgr: create meeting_id
    REST-->>FE: meeting_id
    FE->>WS: connect /ws/meetings/{id}
    WS->>Svc: generate minutes
    Svc->>Pipe: extract_minutes(transcript, on_progress)
    alt 语音上传
        WS-->>FE: event stage {name: asr, progress}
    else 文档上传
        Note over Pipe: TranscriptParser 解析为纯文本，跳过 ASR
    end
    loop runtime
        Pipe->>TaskMgr: update progress
        Pipe->>WS: event stage / partial_*
    end
    WS-->>FE: event stage preprocessing
    WS-->>FE: event stage classifying
    WS-->>FE: event classified_scene
    WS-->>FE: event partial_participants
    WS-->>FE: event partial_key_points
    WS-->>FE: event partial_todo_list
    WS-->>FE: event partial_decisions
    Pipe->>TaskMgr: mark complete
    WS-->>FE: event complete with full minutes
    FE-->>User: 右侧同页逐块渲染进度与纪要；导出 JSON 取自本地 state
```

**设计要点**

- **REST** 仅负责文件上传、返回 `meeting_id`（文件二进制不适合走 WS）
- **WebSocket** 负责会议纪要提取 workflow 步骤进度 + 分字段流式推送 + 最终完成事件
- 前端收到 `partial_*` 事件即增量渲染，无需等全量 JSON
- **单页内** REST 上传成功后立即在右侧结果区订阅 WS；再次提交时断开旧连接、清空右侧状态
- **无持久化**：最终纪要经 `complete` 事件交付前端；刷新页面后结果丢失，需重新上传

---

## 2. REST API

### 2.1 `POST /api/meetings/upload`

**Content-Type**：`multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `file` | File | 是 | 语音（`.mp3` / `.wav` / `.m4a`）或文档（`.txt` / `.srt`） |
| `scene` | string | 否 | 用户手动指定场景：`progress_sync` / `tech_review` / `general`；省略则自动识别 |

**成功响应** `200`：

```json
{
  "meeting_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**错误响应**

| HTTP | code | 场景 |
| --- | --- | --- |
| `400` | `invalid_file_type` | 扩展名不在白名单 |
| `413` | `audio_too_large` | 语音文件超过 `ASR_MAX_SIZE_MB`（默认 25MB） |
| `413` | `file_too_large` | 文档超过 `UPLOAD_MAX_SIZE_MB`（默认 100MB）；message 说明超限 |

错误体示例：

```json
{
  "code": "invalid_file_type",
  "message": "不支持的文件类型，允许：.mp3 .wav .m4a .txt .srt"
}
```

**路由行为**

- **语音** → ASR 转写后进入 workflow
- **文档** → `TranscriptParser` 解析为纯文本，跳过 ASR

### 2.2 `GET /api/health`

**成功响应** `200`：

```json
{
  "status": "ok"
}
```

---

## 3. WebSocket

### 3.1 连接

```
WS /ws/meetings/{meeting_id}
```

- 服务端校验 `meeting_id` 归属；无效 id 拒绝连接或立即推送 `error`（`meeting_not_found`）
- 连接建立后 `MinutesService` 启动纪要生成；事件经同一连接推送

### 3.2 事件枚举

| event | 说明 |
| --- | --- |
| `stage` | 阶段进度（ASR / preprocessing / classifying / extracting / validating） |
| `classified_scene` | 场景分类完成 |
| `partial_participants` | 参会人块 |
| `partial_key_points` | 讨论要点块 |
| `partial_todo_list` | 待办块 |
| `partial_decisions` | 决策块 |
| `complete` | 完成，含完整纪要 |
| `error` | 失败 |

**事件顺序约束**：`stage`（asr，仅语音）→ `stage`（preprocessing）→ `stage`（classifying）→ `classified_scene` → `partial_*`（四块，顺序不限定但 MVP 串行推送）→ `complete` / `error`

每条 WS 消息格式：

```json
{
  "event": "<event_name>",
  "payload": { ... }
}
```

### 3.3 完整 JSON 示例

#### `stage` — ASR 转写（语音上传专用）

```json
{
  "event": "stage",
  "payload": {
    "name": "asr",
    "progress": 45
  }
}
```

#### `stage` — Pipeline 阶段

```json
{
  "event": "stage",
  "payload": {
    "name": "preprocessing",
    "progress": 10
  }
}
```

```json
{
  "event": "stage",
  "payload": {
    "name": "classifying",
    "progress": 20
  }
}
```

```json
{
  "event": "stage",
  "payload": {
    "name": "extracting",
    "progress": 55
  }
}
```

```json
{
  "event": "stage",
  "payload": {
    "name": "validating",
    "progress": 90
  }
}
```

> `stage.name` 取值：`asr` | `preprocessing` | `classifying` | `extracting` | `validating`；`progress` 为 0–100 整数。

#### `classified_scene`

```json
{
  "event": "classified_scene",
  "payload": {
    "scene_id": "progress_sync",
    "confidence": 0.92
  }
}
```

用户手动指定场景时 `confidence` 可省略或为 `1.0`；`scene_id` 为 `progress_sync` / `tech_review` / `general`。

#### `partial_participants`

```json
{
  "event": "partial_participants",
  "payload": {
    "participants": [
      {
        "name": "张三",
        "role": "产品经理",
        "department": "产品部",
        "confidence": 0.95
      }
    ]
  }
}
```

#### `partial_key_points`

```json
{
  "event": "partial_key_points",
  "payload": {
    "key_points": [
      {
        "topic": "登录模块",
        "point": "联调阻塞，需后端接口本周五前就绪",
        "speaker": "李四",
        "original_content": "李四：登录模块联调被阻塞了，后端接口得周五前给"
      }
    ]
  }
}
```

#### `partial_todo_list`

```json
{
  "event": "partial_todo_list",
  "payload": {
    "todo_list": [
      {
        "task": "完成登录接口并联调",
        "owner": "王五",
        "deadline": "本周五",
        "status": "tentative",
        "original_content": "王五负责周五前把登录接口联调完"
      }
    ]
  }
}
```

#### `partial_decisions`

```json
{
  "event": "partial_decisions",
  "payload": {
    "decisions": [
      {
        "decision_content": "采用 JWT 无状态鉴权方案",
        "status": "confirmed",
        "proposer": "架构师",
        "original_content": "架构师：就定 JWT 无状态方案，不再讨论 Session"
      }
    ]
  }
}
```

#### `complete`

```json
{
  "event": "complete",
  "payload": {
    "meeting_id": "550e8400-e29b-41d4-a716-446655440000",
    "minutes": {
      "type": "项目进度例会",
      "started": null,
      "time": null,
      "title": "项目进度站会",
      "scene_id": "progress_sync",
      "industry": "software_dev",
      "participants": [],
      "key_points": [],
      "todo_list": [],
      "decisions": [],
      "extra_info": {}
    }
  }
}
```

> `minutes` 结构与 §4 Schema 一致；四块数组含完整条目（非仅增量 diff）。

#### `error`

```json
{
  "event": "error",
  "payload": {
    "code": "pipeline_failed",
    "message": "Schema 校验失败，重试后仍无法生成有效纪要"
  }
}
```

---

## 4. 数据 Schema

定义于 `backend/app/models/domain.py`。**字段命名以本节为准**；[plan-final §3.2](plan/plan-final.md#32-统一数据模型) 为概念参考，冲突时以本文档为准。

### 4.1 命名映射

| 层级 | 字段名 | 说明 |
| --- | --- | --- |
| REST 上传表单 | `scene` | 可选；用户手动指定场景 |
| JSON 输出 / `complete` | `scene_id` | 场景路由 ID，与 `SceneConfig.scene_id` 一致 |
| JSON 输出 / `complete` | `type` | 场景中文展示名（如 `通用会议`），由 `scene_id` 映射 |
| WS 分类事件 | `scene_id` + `confidence` | 见 §3.3 `classified_scene` |

`scene_id` 与 `type` 映射：

| scene_id | type（中文） |
| --- | --- |
| `progress_sync` | 项目进度例会 |
| `tech_review` | 技术评审会 |
| `general` | 通用会议 |

### 4.2 Pydantic 模型

```python
class Participant(BaseModel):
    name: str
    role: str | None = None
    department: str | None = None
    confidence: float = 1.0

class KeyPoint(BaseModel):
    topic: str | None = None
    point: str
    speaker: str | None = None
    original_content: str | None = None

class TodoList(BaseModel):
    task: str
    owner: str | None = None
    deadline: str | None = None
    status: Literal["confirmed", "tentative"] | None = None
    original_content: str | None = None

class Decision(BaseModel):
    decision_content: str
    proposer: str | None = None
    status: Literal["proposed", "confirmed"] = "proposed"  # tech_review：区分提议 vs 已定
    original_content: str | None = None

class MeetingMinutes(BaseModel):
    type: str | None = None            # 中文展示名，如「通用会议」
    started: str | None = None         # 格式：yyyymmdd H:M
    time: str | None = None            # 时长，如「1h30m」
    title: str | None = None
    scene_id: str
    industry: str = "software_dev"
    participants: list[Participant]
    key_points: list[KeyPoint]
    todo_list: list[TodoList]
    decisions: list[Decision]
    extra_info: dict = {}
```

### 4.3 场景校验要点

由 `OutputProfile` / Validator 执行，非 schema 字段：

| 场景 ID | 校验 |
| --- | --- |
| `progress_sync` | 强调 `todo_list`、阻塞点 |
| `tech_review` | `decisions` 非空；`Decision.status` 区分 `proposed` / `confirmed` |
| `general` | 各字段平衡输出 |

### 4.4 字段约定

- **`scene_id`**：会议场景路由 ID；与上传 API 可选参数 `scene` 同义；`complete` 与导出 JSON 统一用 `scene_id`
- **`type`**：场景中文展示名；由 `scene_id` 映射，供前端按会议类型展示
- **`started`**：会议开始时间，格式 `yyyymmdd H:M`；无法从转写推断时可为 `null`
- **`time`**：会议时长，如 `1h30m`；无法推断时可为 `null`
- **`extra_info`**：扩展信息字典，替代原 `metadata`
- **`Participant`**：不含 `original_content`；`department`、`confidence` 为可选
- **`Decision.status`**：`tech_review` 场景下 Validator 要求区分提议（`proposed`）与已定（`confirmed`）；其他场景默认可均为 `proposed`
- **`original_content`**：`KeyPoint`、`TodoList`、`Decision` 指向原文片段；MVP 校验为子串包含

---

## 5. 错误码

| code | 场景 | 推送通道 |
| --- | --- | --- |
| `audio_too_large` | 语音超 ASR 限制（REST 预检或 ASR 前二次校验） | REST `413` 或 WS `error` |
| `file_too_large` | 文档超 `UPLOAD_MAX_SIZE_MB` 限制 | REST `413` |
| `invalid_file_type` | 扩展名不在白名单 | REST `400` |
| `meeting_not_found` | WS 订阅无效 `meeting_id` | WS 拒绝连接或 `error` |
| `pipeline_failed` | 校验重试后仍失败 | WS `error` |
| `asr_failed` | Whisper 调用失败 | WS `error` |

---

## 6. 环境变量

```
OPENAI_API_KEY=
LLM_MODEL=gpt-4o
ASR_MODEL=whisper-1
ASR_PROVIDER=openai
UPLOAD_MAX_SIZE_MB=100
ASR_MAX_SIZE_MB=25
INDUSTRY=software_dev
```

### 6.1 上传大小分层

| 类型 | 上限 | 校验时机 |
| --- | --- | --- |
| 通用上传（文档类） | `UPLOAD_MAX_SIZE_MB`（默认 100） | REST 上传时 |
| 语音（`.mp3` / `.wav` / `.m4a`） | `ASR_MAX_SIZE_MB`（默认 25，对齐 OpenAI Whisper API 单文件限制） | REST 上传时预检；超过则拒绝并返回明确错误，不创建 `meeting_id`、不进入 ASR |

文档类文件不受 25MB ASR 限制约束；语音文件即使小于 100MB，超过 25MB 亦在上传阶段拒绝。

---

## 7. API 侧交互流程

1. `POST /api/meetings/upload` → 返回 `meeting_id`；`TaskManager` 创建内存任务
2. 客户端连接 `WebSocket /ws/meetings/{id}`；**不跳转页面**
3. `MinutesService` 调用 `extract_minutes()`；每步/每块经 WS 推送事件（详见 [`pipeline-design.md`](pipeline-design.md)）

---

## 8. 安全约束（API 相关）

### 8.1 转写文档解析

`TranscriptParser.parse_transcript(path)` 统一输出纯文本：

| 扩展名 | 规则 |
| --- | --- |
| `.txt` | UTF-8 读入，原样作为转写文本 |
| `.srt` | 逐行解析：跳过序号行（纯数字）与时间轴行（`HH:MM:SS,mmm --> HH:MM:SS,mmm`），保留对白行；多段对白以换行拼接 |

示例：SRT 中 `1`、时间轴行丢弃；`大家好，开始站会。` 与 `今天过 sprint 进度。` 拼接为两段文本输入 preprocessor。

- API Key 环境变量注入
- 上传白名单：`.mp3 .wav .m4a .txt .srt`
- **上传大小分层校验**（详见 §6.1）：
  - 文档类：≤ `UPLOAD_MAX_SIZE_MB`（默认 100MB）
  - 语音类：additionally ≤ `ASR_MAX_SIZE_MB`（默认 25MB）；超出时 REST 上传阶段拒绝（`413` + 明确 message），不创建 `meeting_id`；若漏检则在 ASR 前二次校验并通过 WS 推送 `error`（`code: "audio_too_large"`）
- WS 校验 `meeting_id` 归属，防止越权订阅
- 上传目录定期清理
