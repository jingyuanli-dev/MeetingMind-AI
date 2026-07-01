# MeetingMind-AI 前端实现规格

> **Vue 组件、布局、状态机与目录的权威来源。** 产品交互验收见 [`prd.md`](prd.md) §4；WebSocket 事件与 payload 见 [`api-spec.md`](api-spec.md)；系统架构见 [`architecture.md`](architecture.md)。

---

## 1. 概述

MVP 为**单页应用（SPA）**：`main.ts` → `App.vue` → `views/MeetingView.vue`，**不引入 vue-router**，无页面跳转。

**设计要点**

- REST 上传成功后立即在右侧结果区订阅 WebSocket
- 收到 `partial_*` 事件即增量渲染，无需等全量 JSON
- 再次提交时断开旧 WS 连接、清空右侧状态
- **无持久化**：`complete` 事件交付完整纪要至本地 state；刷新页面后结果丢失，需重新上传

---

## 2. 布局

左右 **40% / 60%** 分栏，`MeetingView.vue` 为根容器。

```mermaid
flowchart TB
    subgraph MeetingVue [MeetingView.vue]
        subgraph left [UploadPanel 左侧 ~40%]
            VoiceTab[VoiceUploadTab]
            DocTab[DocUploadTab]
        end
        subgraph right [ResultPanel 右侧 ~60%]
            Stage[StageProgress]
            Cards[MinutesCards]
            Export[ExportBtn]
        end
    end
    VoiceTab --> useStream[useMeetingStream]
    DocTab --> useStream
    useStream --> Stage
    useStream --> Cards
    useStream --> Export
```

| 区域 | 宽度 | 职责 |
| --- | --- | --- |
| 左侧上传区 | ~40% | Tab 切换、文件选择、场景选择、提交 |
| 右侧结果区 | ~60% | 处理进度、流式纪要、导出与错误态 |

- 首次进入：右侧展示空态提示（「上传文件后在此查看进度与纪要」）
- 再次提交：右侧清空上一轮结果，重新订阅新 `meeting_id` 的 WebSocket

---

## 3. 组件规格

| 组件 / Composable | 文件路径 | 职责 |
| --- | --- | --- |
| `MeetingView` | `views/MeetingView.vue` | 单页根布局，左右分栏容器 |
| `UploadPanel` | `components/upload/UploadPanel.vue` | 左侧上传区：Tab 切换、场景选择、提交 |
| `VoiceUploadTab` | `components/upload/VoiceUploadTab.vue` | 语音文件选择（`.mp3` / `.wav` / `.m4a`） |
| `DocUploadTab` | `components/upload/DocUploadTab.vue` | 转写文档选择（`.txt` / `.srt`） |
| `ResultPanel` | `components/result/ResultPanel.vue` | 右侧结果区：进度、纪要卡片、导出、错误态 |
| `StageProgress` | `components/result/StageProgress.vue` | workflow 步骤进度展示（含 ASR 进度） |
| `MinutesCards` | `components/result/MinutesCards.vue` | 四块纪要卡片，随 `partial_*` 增量填充 |
| `ExportBtn` | `components/result/ExportBtn.vue` | 收到 `complete` 后导出 JSON |
| `useMeetingStream` | `composables/useMeetingStream.ts` | 上传 → WS 连接 → 事件分发 → 断连处理 |
| `meetingApi` | `services/meetingApi.ts` | REST：POST upload |

### 3.1 `UploadPanel` / Tab 行为

**语音 Tab**

| 元素 | 行为 |
| --- | --- |
| 文件选择 | 支持拖拽或点击选择 |
| 类型提示 | 音频：`.mp3` / `.wav` / `.m4a` |
| 场景选择 | 下拉：`自动识别` / `progress_sync` / `tech_review` / `general` |
| 提交 | POST 上传 → 返回 `meeting_id` → 右侧建立 WebSocket，**不离开当前页** |
| 校验失败 | 左侧或全局 Toast 展示 REST 错误（非法类型、超大文件等） |

**文档 Tab**

| 元素 | 行为 |
| --- | --- |
| 文件选择 | 支持拖拽或点击选择 |
| 类型提示 | 转写文档：`.txt`、`.srt` |
| 场景选择 | 同语音 Tab |
| 提交 | 同语音 Tab；跳过 ASR，直接进入预处理 |
| 校验失败 | 同语音 Tab |

两个 Tab 共用同一场景选择与提交逻辑，仅文件类型与白名单不同。

### 3.2 `ResultPanel` 行为

| 区域 | 行为 |
| --- | --- |
| 顶部进度 | 提交后立即展示；stage：`preprocessing` → `classifying` → `extracting` → `validating`（语音上传时 ASR 阶段可展示进度） |
| 场景信息 | 可选展示 `classified_scene` + `confidence` |
| 中部四卡 | 参会人 / 讨论要点 / 待办 / 决策；随 `partial_*` 事件增量填充 |
| 操作区 | 收到 `complete` 后显示「导出 JSON」按钮 |
| 错误态 | 收到 `error` 事件时在右侧展示 message，左侧可重新选择文件提交 |
| 断连 | WebSocket 断连时在右侧提示；若本地已收到 `complete` 则保留展示与导出能力；否则重新上传 |

### 3.3 卡片空态 → 骨架 → 内容

每块纪要卡片三态：

1. **空态**：未收到对应 `partial_*` 事件，展示占位文案
2. **骨架**：收到 `stage(extracting)` 后可选展示 loading 骨架
3. **内容**：收到 `partial_*` 后渲染条目列表

---

## 4. `useMeetingStream` 状态机

### 4.1 本地 State 结构

```typescript
interface MeetingStreamState {
  status: 'idle' | 'uploading' | 'connecting' | 'streaming' | 'complete' | 'error' | 'disconnected'
  meetingId: string | null
  currentStage: { name: string; progress: number } | null
  classifiedScene: { scene_id: string; confidence?: number } | null
  partials: {
    participants: Participant[]
    key_points: DiscussionPoint[]
    action_items: ActionItem[]
    decisions: Decision[]
  }
  minutes: MeetingMinutes | null  // complete 事件填充
  error: { code: string; message: string } | null
}
```

类型定义与 [`api-spec.md` §4](api-spec.md#4-数据-schema) 对齐。

### 4.2 状态转换

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> uploading: submit(file)
    uploading --> connecting: REST 200 + meeting_id
    uploading --> error: REST 4xx
    connecting --> streaming: WS open
    connecting --> error: WS 拒绝 / meeting_not_found
    streaming --> streaming: stage / partial_* / classified_scene
    streaming --> complete: complete 事件
    streaming --> error: error 事件
    streaming --> disconnected: WS close（未完成）
    complete --> disconnected: WS close（保留 minutes）
    idle --> uploading: 再次提交（断旧 WS + 清空 state）
    error --> uploading: 用户重新提交
    disconnected --> uploading: 用户重新提交
```

### 4.3 事件分发

Composable 订阅 WS 消息后按 `event` 字段分发（事件名与 payload 详见 [`api-spec.md` §3](api-spec.md#3-websocket)）：

| event | state 更新 |
| --- | --- |
| `stage` | `currentStage = payload` |
| `classified_scene` | `classifiedScene = payload` |
| `partial_participants` | `partials.participants = payload.participants` |
| `partial_key_points` | `partials.key_points = payload.key_points` |
| `partial_action_items` | `partials.action_items = payload.action_items` |
| `partial_decisions` | `partials.decisions = payload.decisions` |
| `complete` | `minutes = payload.minutes`；`status = 'complete'` |
| `error` | `error = payload`；`status = 'error'` |

### 4.4 再次提交

用户点击提交时：

1. 若存在旧 WS 连接 → `close()`
2. 重置 `partials`、`minutes`、`error`、`currentStage`、`classifiedScene`
3. `status = 'uploading'` → 走 REST 上传 → 新 `meeting_id` → 新 WS

### 4.5 导出

`ExportBtn` 在 `status === 'complete'` 且 `minutes !== null` 时可用；导出 JSON 取自 `minutes` 本地 state，文件名建议 `{meeting_id}.json`。

---

## 5. UI 状态转换总览

| 阶段 | 右侧 UI |
| --- | --- |
| 首次进入 | 空态提示 |
| 提交后 | 进度条 + 四卡空态/骨架 |
| 流式生成 | 进度更新 + 四卡逐块填充 |
| 完成 | 四卡完整 + 导出按钮 |
| 错误 | 错误 message + 左侧可重试 |
| 断连（未完成） | 断连提示 + 需重新上传 |
| 断连（已完成） | 保留纪要展示与导出 |

---

## 6. 技术栈与依赖

| 类别 | 选型 |
| --- | --- |
| 框架 | Vue 3 + Vite + TypeScript |
| UI 库 | Element Plus |
| WS 客户端 | **原生 WebSocket**（MVP 不引入 `@vueuse/core`） |

**本地开发联调**

- Vite dev server（`:5173`）通过 `vite.config.ts` **代理** `/api` 与 `/ws` 至 `http://localhost:8000`，前端请求使用相对路径，无需 `VITE_API_BASE_URL`
- WebSocket 连接示例：`ws://${location.host}/ws/meetings/{meeting_id}`（经 proxy 转发至后端）
- 后端需允许 `http://localhost:5173` 的 CORS（FastAPI `CORSMiddleware`）

```typescript
// vite.config.ts 示意
export default defineConfig({
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
})
```

**前端依赖**

```
vue
vite
typescript
element-plus
```

> MVP **不引入 vue-router**：`main.ts` → `App.vue` → `MeetingView.vue` 单页完成上传与流式结果展示。

---

## 7. MVP 范围（P0）

| 模块 | 范围 |
| --- | --- |
| 前端 | Vue 单页 `MeetingView.vue`（左侧上传 Tab + 右侧流式结果区）、JSON 导出 |

---

## 8. 目录结构

```
frontend/
├── public/
├── src/
│   ├── assets/
│   ├── components/
│   │   ├── upload/
│   │   │   ├── UploadPanel.vue        # 左侧：Tab + 场景 + 提交
│   │   │   ├── VoiceUploadTab.vue     # .mp3 / .wav / .m4a
│   │   │   └── DocUploadTab.vue       # .txt / .srt
│   │   └── result/
│   │       ├── ResultPanel.vue        # 右侧：进度 + 卡片 + 导出 + 错误态
│   │       ├── StageProgress.vue      # 可选子组件；亦可内联于 ResultPanel
│   │       ├── MinutesCards.vue
│   │       └── ExportBtn.vue
│   ├── composables/
│   │   └── useMeetingStream.ts        # 上传 → WS → 事件分发
│   ├── services/
│   │   └── meetingApi.ts              # POST upload
│   ├── views/
│   │   └── MeetingView.vue            # 单页左右分栏根视图
│   ├── App.vue                        # 直挂 MeetingView，无 router
│   └── main.ts
├── package.json
└── vite.config.ts
```

---

## 9. 用户侧交互流程

1. 用户在 `MeetingView.vue` 左侧 Tab 选择**语音**或**文档**，可选指定场景
2. 点击提交 → REST 上传 → 右侧 `useMeetingStream` 连接 WebSocket；**不跳转页面**
3. `MinutesCards` 随 `partial_*` 增量渲染；`complete` 后 `ExportBtn` 导出 JSON

与 [`api-spec.md` §1 时序图](api-spec.md#1-端到端时序)、[`prd.md` §3–§4](prd.md) 一致。
