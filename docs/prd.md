# MeetingMind-AI 产品需求文档（PRD）

> **产品验收以本文为准。** 技术实现见 [`architecture.md`](architecture.md)；决策背景与方案融合见 [`plan/plan-final.md`](plan/plan-final.md)。

---

## 1. 项目目标

### 1.1 产品基准（验收锚点）

**输入**：会议录音或转写文本。

**输出**：结构化会议纪要，包含参会人、讨论要点、待办事项、决策结论四块。结构化纪要应覆盖：

1. **参会人列表** — 含角色信息
2. **关键讨论要点** — 能还原会议重点
3. **待办事项** — 标注负责人与截止时间
4. **决策结论** — 沉淀明确的会议结果

> 以上四块为 MVP 最低验收标准；字段细节与 `original_content` 要求见 [§5.3](#53-结构化与数据可追溯)。

### 1.2 V2 增强目标（在基准之上）

MeetingMind-AI V2 将 V1「单次 LLM 调用 + 通用 Prompt → JSON」升级为可演示的 Web 应用，在 [§1.1](#11-产品基准验收锚点) 四块基准之上，增加场景分类路由、数据可追溯与流式交付能力。

| 目标 | 说明 |
| --- | --- |
| 场景分类路由 | 根据会议场景类型（项目进度例会 / 技术评审 / 通用）调整输出侧重 |
| 结构化输出 | 见 [§1.1](#11-产品基准验收锚点) 四块基准 |
| 数据可追溯 | 每条结构化信息附带原文 `original_content` 字段，便于核对 |
| 流式体验 | 生成过程中逐块推送，用户无需等待全量结果 |
| MVP 工期 | **1–2 天**可演示；非核心能力仅预留接口 |

### 1.3 MVP 范围摘要

- **行业领域**：仅软件开发（`software_dev`）
- **会议场景类型**：`progress_sync`（项目进度例会）、`tech_review`（技术评审）、`general`（兜底）
- **应用形态**：前后端分离单页 Web 应用；左侧上传（语音 / Whisper 转写文档）、右侧实时展示进度与纪要；WebSocket 流式推送

> 术语与代码标识符见 [`architecture.md` §1.4](architecture.md#14-术语与标识符)。

---

## 2. 用户角色

MVP 采用**单一匿名用户**，不区分记录者与参会者，不引入登录与权限。

| 角色 | 描述 | MVP 权限 |
| --- | --- | --- |
| 用户 | 上传会议音频或转写文本，查看并导出纪要 | 文件上传、WebSocket 订阅、JSON 导出 |

**明确不做**：用户注册/登录、RBAC、多租户、会议共享链接。

---

## 3. 业务流程

```mermaid
flowchart LR
    Select[左侧选择上传 Tab] --> Pick[选择文件]
    Pick --> Optional[可选指定场景]
    Optional --> Submit[点击提交]
    Submit --> Right[右侧实时展示进度]
    Right --> Stream[四块纪要逐块出现]
    Stream --> Export[导出 JSON]
```

### 3.1 主流程

1. 用户在**单页左侧**切换上传 Tab：**语音上传**（`.mp3` / `.wav` / `.m4a`）或**文档上传**（`.txt` / `.srt`）
2. 可选指定会议场景类型（`自动识别` / `progress_sync` / `tech_review` / `general`）；指定后跳过自动识别
3. 点击提交后**不跳转页面**；右侧结果区清空旧内容，建立 WebSocket，实时展示会议纪要提取流程进度
4. 四块纪要——**参会人、讨论要点、待办、决策**——随生成进度在右侧逐块出现
5. 生成完成后可在右侧**导出 JSON**（数据来自 `complete` 事件本地 state）；**刷新页面后结果丢失**，需重新上传

### 3.2 场景识别规则

| 条件 | 行为 |
| --- | --- |
| 用户手动指定场景 | 使用指定场景，跳过自动识别 |
| 自动识别高置信 | 路由至 `progress_sync` / `tech_review` |
| 自动识别低置信或未知 | 回退至 `general` |
| 用户指定未知场景 ID | 后端兜底 `general` |

识别结果通过 WebSocket 推送 `classified_scene` 与 `confidence`，右侧结果区可展示（调试信息即可，无需精美 UI）。

### 3.3 会议场景类型与输出侧重

| 场景 ID | 名称 | MVP | 输出侧重 |
| --- | --- | --- | --- |
| `progress_sync` | 项目进度例会 | 实现 | 强调 action_items、阻塞点 |
| `tech_review` | 技术评审会 | 实现 | decisions 必填；区分提议 vs 已定 |
| `general` | 通用兜底 | 实现 | 各字段平衡输出 |
| `brainstorm` / `cross_team` | 头脑风暴 / 跨部门协调 | 预留 | 不实现识别与路由 |

### 3.4 行业领域

| 行业 ID | MVP | 说明 |
| --- | --- | --- |
| `software_dev` | 实现 | 开发术语、研发角色词表、阻塞项等待办模式 |
| `medical` / `legal` / 其他 | 预留 | 不实现词表与 Prompt |

---

## 4. 页面交互

**单页应用（SPA）**，左右分栏，无路由跳转。WebSocket 事件名与 payload 详见 [`api-spec.md` §3](api-spec.md#3-websocket)；前端实现规格见 [`ui-spec.md`](ui-spec.md)。

```mermaid
flowchart LR
    subgraph left [左侧上传区]
        TabVoice[语音上传 Tab]
        TabDoc[文档上传 Tab]
        Scene[场景选择]
        Submit[提交按钮]
    end
    subgraph right [右侧结果区]
        Progress[阶段进度]
        Cards[四块纪要卡片]
        Export[导出 JSON]
    end
    Submit -->|REST + WS| Progress
    Progress --> Cards
    Cards --> Export
```

### 4.1 整体布局（MeetingView.vue）

| 区域 | 宽度建议 | 职责 |
| --- | --- | --- |
| 左侧上传区 | ~40% | Tab 切换、文件选择、场景选择、提交 |
| 右侧结果区 | ~60% | 处理进度、流式纪要、导出与错误态 |

- 首次进入：右侧展示空态提示（「上传文件后在此查看进度与纪要」）
- 再次提交：右侧清空上一轮结果，重新订阅新 `meeting_id` 的 WebSocket

### 4.2 左侧上传区

#### Tab：语音上传

| 元素 | 行为 |
| --- | --- |
| 文件选择 | 支持拖拽或点击选择 |
| 类型提示 | 音频：`.mp3` / `.wav` / `.m4a` |
| 场景选择 | 下拉：`自动识别` / `progress_sync` / `tech_review` / `general` |
| 提交 | POST 上传 → 返回 `meeting_id` → 右侧建立 WebSocket，**不离开当前页** |
| 校验失败 | 在左侧或全局 Toast 展示 REST 错误（非法类型、超大文件等） |

#### Tab：文档上传

| 元素 | 行为 |
| --- | --- |
| 文件选择 | 支持拖拽或点击选择 |
| 类型提示 | 转写文档：`.txt`（纯文本）、`.srt`（字幕）；后端解析为统一纯文本后进入会议纪要提取流程 |
| 场景选择 | 同语音 Tab |
| 提交 | 同语音 Tab；跳过 ASR，直接进入预处理 |
| 校验失败 | 同语音 Tab |

> 两个 Tab 共用同一场景选择与提交逻辑，仅文件类型与白名单不同。

### 4.3 右侧结果区

| 区域 | 行为 |
| --- | --- |
| 顶部进度 | 提交后立即展示；stage：`preprocessing` → `classifying` → `extracting` → `validating`（语音上传时 ASR 阶段可展示进度） |
| 场景信息 | 可选展示 `classified_scene` + `confidence` |
| 中部四卡 | 参会人 / 讨论要点 / 待办 / 决策；随 `partial_*` 事件增量填充（空态 → 骨架 → 内容） |
| 操作区 | 收到 `complete` 后显示「导出 JSON」按钮 |
| 错误态 | 收到 `error` 事件时在右侧展示 message，左侧可重新选择文件提交 |
| 断连 | WebSocket 断连时在右侧提示；若本地已收到 `complete` 则保留展示与导出能力；否则重新上传 |

---

## 5. 功能验收标准

验收数据集：[`data/mock_transcripts/`](../data/mock_transcripts/) 下 3 份 mock 转写。

| 文件 | 用途 |
| --- | --- |
| `progress_sync.txt` | 项目进度例会专项样例 |
| `tech_review.txt` | 技术评审会专项样例 |
| `general_mixed.txt` | 混合/边界会议，验证低置信度回退 `general` |

### 5.1 上传与 ASR

- **Given** 用户上传转写文档（`.txt` / `.srt`） **When** 会议纪要提取流程启动 **Then** 跳过 ASR，解析为纯文本后进入预处理
- **Given** 用户上传音频 **When** ASR 完成 **Then** 得到文本并进入会议纪要提取流程（测试环境可用 MockASR 测试替身）
- **Given** 非法扩展名或超过大小限制 **When** 提交上传 **Then** REST 返回明确错误，不创建 meeting

### 5.2 场景与输出差异

- **Given** `progress_sync.txt` **When** 生成完成 **Then** `action_items` 非空，输出强调阻塞点
- **Given** `tech_review.txt` **When** 生成完成 **Then** `decisions` 非空
- **Given** `general_mixed.txt` **When** 自动识别低置信 **Then** 回退 `general`，仍产出完整四块结构

### 5.3 结构化与数据可追溯

对照 [§1.1 产品基准](#11-产品基准验收锚点) 验收四块输出质量。

- **Given** 任意成功生成的纪要 **When** 检查字段 **Then** 包含 `participants`、`key_points`、`action_items`、`decisions`
- **Given** 结构化实体 **When** 检查 `original_content` **Then** 各实体含 `original_content` 字段；MVP 校验为 `original_content` 是原文子串
- **Given** Schema 校验失败 **When** 重试 1 次仍失败 **Then** WebSocket 推送 `error` 事件

### 5.4 流式交付

- **Given** 会议纪要提取流程运行 **When** 各步骤完成 **Then** WS 按序推送 `stage` → `partial_*` → `complete`
- **Given** 收到 `complete` **When** 检查 payload **Then** 含完整 `minutes`，与前端展示及导出 JSON 一致

### 5.5 前端

- **Given** 用户在左侧点击提交 **When** 上传成功 **Then** 不跳转页面，右侧 WebSocket 连接成功，阶段进度与四块卡片增量渲染
- **Given** 用户切换语音 / 文档 Tab **When** 选择对应格式文件并提交 **Then** 右侧均正确展示进度与纪要
- **Given** 收到 `complete` **When** 点击导出 **Then** 下载有效 JSON 文件

---

## 6. 异常场景

| 场景 | 预期行为 |
| --- | --- |
| 不支持的文件类型 | 左侧上传区 / REST 拒绝，提示允许的类型 |
| 文件超过大小限制 | 拒绝上传，不创建 meeting |
| ASR 失败（网络 / API 错误） | WebSocket `error`；右侧结果区展示失败原因 |
| 场景识别低置信 | 自动回退 `general`；右侧 UI 可展示识别结果 |
| 用户指定未知场景 ID | 后端兜底 `general` |
| LLM 输出 Schema 校验失败 | 重试 1 次；仍失败 → `error` |
| `original_content` 与原文子串不匹配 | Validator 检出（MVP：子串包含检查） |
| 超长会议文本 | MVP 截断 + 日志；不做 Map-Reduce |
| WebSocket 断连 | 右侧提示；本地已有 `complete` 数据则保留展示/导出；否则重新上传 |
| 刷新页面 | 右侧结果清空；需重新上传文件 |
| 无效 meeting_id 订阅 WS | 拒绝连接或立即 `error` |

---

## 7. MVP 边界

### 7.1 必须做（P0）

| 模块 | 范围 |
| --- | --- |
| Web 应用 | 单页左右分栏（上传 Tab + 流式结果区）、JSON 导出 |
| 会议纪要提取流程 | 预处理 → 场景分类路由 → multi-agent 分块提取 → 合并与 schema 校验 |
| 会议场景类型 | `progress_sync` / `tech_review` / `general` |
| 行业领域 | 仅 `software_dev` |
| 通信 | REST 上传 + WebSocket 流式（无服务端持久化） |
| ASR / LLM | 生产：OpenAI Whisper + OpenAI LLM；测试：MockASR / MockLLM |
| 测试 | 3 份 mock 转写 + pytest 基础用例 |

### 7.2 接口预留（Stub，不实现细节）

| 模块 | MVP 行为 |
| --- | --- |
| `brainstorm` / `cross_team` | 不实现识别与专用 Prompt |
| `medical` / `legal` 等行业 | 不实现词表；接口抛 `NotImplementedError` 或 fallback |
| `FormalityAdapter` | 返回原 Prompt，注释预留 |
| `ChunkSummarizer` | 超长文本截断 + TODO 日志 |
| `NLIValidator` | 仅子串包含检查 |

技术侧 Stub 详情见 [`architecture.md` §4.2](architecture.md#42-预留接口stub不实现细节)。

---

## 8. 后续优化

超出 MVP 的路线图（不含实现细节）：

- Golden set 自动化评估、长文本 Map-Reduce、json_repair
- **MongoDB / 历史纪要查询**（`GET /api/meetings/{id}`、刷新后恢复）
- **Whisper verbose_json（`.json`）/ WebVTT（`.vtt`）** 文档解析
- 按 `IndustryProvider` 模板接入医疗、法律等行业
- 按 `SceneProvider` 模板接入 `brainstorm`、`cross_team` 等场景
- 正式度维度（`FormalityAdapter`）、NLI 深度事实校验
- Jira / 飞书集成、RAG 历史纪要检索、多模态 OCR
- 若需复杂 SQL 报表，评估 PostgreSQL 或 PG 同步
- faster-whisper 本地 ASR

决策背景见 [`plan/plan-final.md` Task 05](plan/plan-final.md#task-05后续优化超出-mvp)。

---

## 9. Out of Scope（不做功能）

> **本节用于防止功能过度扩展。** MVP 及近期迭代均不做以下能力。

| 不做 | 原因 / 何时考虑 |
| --- | --- |
| 用户登录 / 注册 / RBAC / 多租户 | MVP 单一匿名用户；有协作需求时再设计 |
| LangGraph 或第三方 workflow 引擎 | MVP 已采用 OpenAI API + multi-agent 编排满足需求；见 [ADR-002](logs/adr/002-mvp-tech-stack-scheme-a.md) |
| React 前端 | 已选定 Vue 3 |
| PostgreSQL / 关系型报表 | MVP 无 DB；复杂报表时再评估 MongoDB 或 PG |
| MongoDB / 纪要持久化 / 历史查看 | MVP 纯内存 + 前端本地 state；见 §8 后续优化 |
| Whisper `.json` / `.vtt` 文档格式 | MVP 仅 `.txt` / `.srt`；见 §8 后续优化 |
| 说话人分离（Diarization） | Whisper MVP 无 diarization；见 plan-final ASR 限制 |
| 实时会议录音 | 仅支持文件上传，非流式采集 |
| `brainstorm` / `cross_team` 场景识别与专用 Prompt | 预留 `SceneProvider` 接口，二期接入 |
| 医疗 / 法律等行业词表 | 预留 `IndustryProvider` 接口，二期接入 |
| Jira / 飞书 / Slack 集成 | 产品集成，非 MVP 核心链路 |
| RAG 历史纪要检索 | 需向量库与索引基础设施 |
| 多模态 OCR（白板拍照） | 超出文本/音频输入范围 |
| Golden set 自动化评估流水线 | 质量工程，MVP 后引入 |
| faster-whisper 本地 ASR | 生产默认 OpenAI Whisper API |
| 正式度适配（董事会 vs 白板讨论） | 预留 `FormalityAdapter`，MVP 不区分 |
