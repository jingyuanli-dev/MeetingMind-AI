---
name: 1-2天工期重估
overview: 在 TranscriptParser 仅 txt/srt、去掉 MongoDB（无历史查看、无 vue-router）前提下，从零实现约 18–24 人时；2 天完成可演示 MVP 可行性提升至 ~85%。

> **历史文档**：撰写时含 ASR/音频上传方案；**当前 MVP 已移除 ASR**，输入仅为 `.txt` / `.srt` 转写文档。下文 ASR 相关条目仅供追溯，不代表现行架构。
todos:
  - id: skeleton-models
    content: 创建 backend 骨架：config、domain.py、TaskManager 内存态、MockLLM 可运行的 extract_minutes 空编排（无 MongoDB）
    status: pending
  - id: pipeline-slim
    content: 精简 pipeline 五文件 + TranscriptParser（仅 .txt/.srt）+ 3 mock txt + test_pipeline.py
    status: pending
  - id: api-ws
    content: REST 上传 + WS 全事件协议 + minutes_service 编排（无 GET /meetings/{id}、无 repository）
    status: pending
  - id: frontend-stream
    content: App.vue 直挂 MeetingView（无 vue-router）+ useMeetingStream + 合并 Upload/Result 组件
    status: pending
  - id: openai-tune
    content: 接入 Whisper/OpenAI 实跑，Prompt 微调至 PRD §5.2 三场景验收通过
    status: pending
  - id: sync-docs
    content: 实现前同步更新 architecture.md / prd.md 中 MongoDB、GET API、文档格式、router 相关条目
    status: pending
isProject: false
---

# MeetingMind-AI 1–2 天工期重估与模块精简方案（修订 v2）

## 用户确认的 Scope 削减

| 决策 | 做法 | 影响 |
| --- | --- | --- |
| **TranscriptParser** | 仅 `.txt` + `.srt` | 去掉 `.json`（Whisper verbose_json）与 `.vtt` 解析 |
| **去掉 MongoDB** | 纯内存 `TaskManager`；`complete` 事件携带全量纪要 | 去掉历史查看、`GET /api/meetings/{id}`、`minutes_repository`、`db/mongo.py`、motor 依赖、docker 中 Mongo 服务 |
| **前端极简化** | `App.vue` 直挂 `MeetingView`，**不引入 vue-router** | 去掉 `router/`、`meetingApi.getMinutes()`；断连后无 GET 兜底，靠 `complete` 本地状态或重新上传 |

> 实现前需同步 [`docs/architecture.md`](docs/architecture.md) 与 [`docs/prd.md`](docs/prd.md) 中相关条目（见文末「文档同步清单」）。

---

## 现状

- 仓库**零代码**；architecture §6 原规划 ~60 文件，对 1–2 天 MVP 偏「二期架构」。
- **v2 修订后**目标 ~**22–25 文件**，较 v1 精简方案再减 ~6 文件 + ~3–4h 工时。

---

## 结论：1–2 天是否可行？（修订后）

| 场景 | 判定 | 说明 |
| --- | --- | --- |
| 原 architecture 全量 P0 | 偏勉强（~60%） | 含 MongoDB + 四格式 Parser + GET 兜底 |
| v1 精简（合并抽象层） | 2 天可行（~80%） | ~22–28h |
| **v2 精简（+ 无 Mongo + txt/srt + 无 router）** | **2 天可行（~85%）** | **~18–24h**；1 天纯 Demo 仍偏紧但比 v1 现实 |
| 1 天硬 deadline | 中等风险（~50%） | 可砍 ASR 实跑，文档路径 + Mock 先演示 |

```mermaid
gantt
    title 推荐 2 天排期（v2 无 Mongo）
    dateFormat HH:mm
    axisFormat %H:%M

    section Day1_AM
    骨架_domain_TaskManager        :d1a, 00:00, 1.5h
    pipeline_五文件                :d1b, after d1a, 3h

    section Day1_PM
    REST_WS_MinutesService         :d1c, after d1b, 2.5h
    TranscriptParser_txt_srt_ASR   :d1d, after d1c, 1.5h
    mock_pytest_MockLLM            :d1e, after d1d, 1.5h

    section Day2_AM
    Vue_无router_流式              :d2a, 08:00, 3.5h

    section Day2_PM
    OpenAI_Prompt微调_联调         :d2b, after d2a, 4h
```

**仍存在的最大风险**

1. 4 路 LLM 提取 + 场景 Prompt 微调（2–4h，与存储无关）
2. WS 全事件协议前后端联调（2–3h）
3. `.srt` 时间轴/序号剥离的边界 case（比 vtt/json 简单，约 0.5h）

---

## 去掉 MongoDB 能省多少？

**能继续缩减，且收益明确。** 不是只删一个数据库，而是整条「持久化 + 历史读取 + 断连兜底」链路都可删。

### 可删除的后端模块

| 删除项 | 原职责 |
| --- | --- |
| `db/mongo.py` | Motor 连接 |
| `services/minutes_repository.py` | 写/读 MeetingMinutes |
| `GET /api/meetings/{id}` | 历史纪要查询 |
| `motor` 依赖 | async MongoDB driver |
| `MONGODB_URI` / `MONGODB_DB` 环境变量 | 配置 |
| docker-compose 中 Mongo 服务 | 部署 |
| `test_api.py` 中 GET 断言 | 验收用例 |

### 保留/调整

| 模块 | v2 行为 |
| --- | --- |
| `TaskManager` | **保留**：`meeting_id` → 运行时状态、WS 归属校验、进行中进度 |
| `complete` WS 事件 | **保留**：payload 含完整 `minutes`，前端导出 JSON 的数据源 |
| 可选：`TaskManager` 完成态缓存 | 进程内 dict 存 `{meeting_id: minutes}`，**仅用于同会话 WS 重连**；进程重启仍丢失；**不暴露 GET API** |

### 前端连带简化

| 删除/简化 | 说明 |
| --- | --- |
| `vue-router` + `router/index.ts` | `main.ts` → `App.vue` → `MeetingView.vue` 即可 |
| `meetingApi.getMinutes()` | 仅保留 `upload()` |
| 断连 UX | PRD 原「complete 后 GET 兜底」→ 改为「提示断连；若本地已有 complete 数据则保留展示；否则重新上传」 |
| 刷新页面 | 结果丢失（接受为 MVP 权衡） |

### 放弃的 PRD 验收项（需文档标注 Out of Scope）

- §5.4：`Given complete When GET meeting_id Then 返回一致纪要` — **删除**
- §3.1 第 5 点「刷新页面可通过 id 重新加载」— **删除**
- §6 断连行「已 complete 的可 GET 兜底」— **改为本地 state 保留**

**省工时：约 2–3h**（Mongo 接线 + repository + GET 测试 + docker + 前端 getMinutes 逻辑）。

---

## TranscriptParser：仅 txt + srt

| 格式 | 处理 | 复杂度 |
| --- | --- | --- |
| `.txt` | 读入 UTF-8 纯文本 | 极低 |
| `.srt` | 正则去序号 + 时间轴行，拼接对白 | 低 |
| ~~`.json`~~ | ~~解析 Whisper verbose_json segments~~ | 砍掉 |
| ~~`.vtt`~~ | ~~WEBVTT header + 时间轴~~ | 砍掉 |

- 上传白名单：`.txt .srt`（现行；撰写时曾含 `.mp3 .wav .m4a`）
- `DocUploadTab` 类型提示仅两种
- **省工时：约 0.5–1h**（相对四格式方案）

---

## 分项工时估算（v2 修订）

| 模块 | 估时 v1 | **估时 v2** | 变化 |
| --- | --- | --- | --- |
| 骨架 + config | 1h | 1h | — |
| domain + task models | 1h | 1h | — |
| ~~MongoDB~~ | 1h | **0** | -1h |
| Pipeline 核心 | 4–6h | 4–6h | — |
| REST 上传 | 1.5h | 1h | 无 GET |
| WS + TaskManager | 2.5h | 2h | 无写库步骤 |
| MinutesService | 1.5h | 1h | 无 repository |
| ASR | 1h | 1h | — |
| LLM Client | 0.5h | 0.5h | — |
| TranscriptParser | 1.5h | **1h** | 仅 txt/srt |
| Vue 前端 | 3–4h | **2.5–3h** | 无 router、无 getMinutes |
| Mock + pytest | 2h | **1.5h** | 少 GET 集成测 |
| 联调 + Prompt | 3–4h | 3–4h | — |
| **合计** | ~22–28h | **~18–24h** | **-4h 左右** |

---

## 模块精简评估（v2 合并 v1 + 新增删除项）

### A. 建议合并（v1 保留）

- `pipeline/extractors/` → 单文件 `extractors.py`
- `profiles/scene/` → `scene_configs.py` 字典
- `asr/*` → `asr_service.py`；`llm/*` → `llm_client.py`
- `stream_service` / `upload_storage` 内联合并
- 前端 8 组件 → `UploadPanel` + `ResultPanel`

### B. v2 新增：整模块删除

| 模块 | 原因 |
| --- | --- |
| `db/mongo.py` | 无持久化 |
| `minutes_repository.py` | 无持久化 |
| `GET /api/meetings/{id}` | 无历史查看 |
| `vue-router` | 单页无路由需求 |
| `meetingApi.getMinutes` | 同上 |
| `profiles/industry/medical.py` | Stub 不建 |
| `utils/json_repair.py` | 不启用 |

### C. 必须保留

| 模块 | 原因 |
| --- | --- |
| `models/domain.py` | Pydantic schema + 校验 |
| `pipeline/extract_minutes.py` | 编排入口 + WS 回调 |
| `classify_scene.py` | 三场景路由验收 |
| `merge_and_validate.py` | Schema + 子串 + 重试 |
| `task_manager.py` | meeting_id 归属 + 运行时进度 |
| `minutes_service.py` | 解析 / pipeline / WS 协调 |
| `useMeetingStream.ts` | WS 状态机 |
| `complete` 含全量 minutes | 导出 JSON 唯一数据源 |

---

## v2 推荐目录（~22 文件）

```
backend/app/
├── main.py
├── config.py
├── models/domain.py, request.py, task.py
├── api/routes/meetings.py          # POST upload + GET /health（无 GET minutes）
├── api/routes/ws_meetings.py
├── services/
│   ├── minutes_service.py
│   ├── task_manager.py             # 可选：完成后内存缓存 minutes
│   ├── upload_service.py
│   ├── transcript_parser.py        # 仅 .txt / .srt
│   ├── transcript_parser.py
│   └── llm_client.py
│   └── llm_client.py
├── pipeline/
│   ├── extract_minutes.py
│   ├── preprocess_transcript.py
│   ├── classify_scene.py
│   ├── extractors.py
│   └── merge_and_validate.py
└── profiles/
    ├── scene_configs.py
    └── software_dev.py

frontend/src/
├── App.vue                         # 直挂 MeetingView
├── views/MeetingView.vue
├── components/UploadPanel.vue, ResultPanel.vue
├── composables/useMeetingStream.ts
├── services/meetingApi.ts          # 仅 upload()
└── main.ts                         # 无 router

data/mock_transcripts/*.txt         # 3 份 mock（纯 txt，不走 srt 路径）
backend/tests/test_pipeline.py, test_api.py
```

**docker-compose（可选）**：仅 `backend + frontend`，或本地双终端，**不含 MongoDB**。

---

## 数据流变化（无 MongoDB）

```mermaid
sequenceDiagram
    participant FE as VueFrontend
    participant REST as FastAPI_REST
    participant WS as WebSocket
    participant TM as TaskManager_memory
    participant Pipe as extract_minutes

    FE->>REST: POST upload
    REST->>TM: create meeting_id
    REST-->>FE: meeting_id
    FE->>WS: connect
    WS->>Pipe: generate minutes
    loop stream
        Pipe->>WS: stage / partial_*
        WS-->>FE: incremental render
    end
    Pipe->>TM: mark complete optional cache
    WS-->>FE: complete with full minutes
    Note over FE: export JSON from local state
```

---

## 文档同步清单（实现前改 P0 文档）

| 文件 | 需改条目 |
| --- | --- |
| [`architecture.md`](docs/architecture.md) | §1 分层图去 MongoDB；§2 存储改为纯内存；§5.3 删 GET API；§5.4 删 MONGODB 变量；§6 目录树；上传白名单 `.txt .srt` |
| [`prd.md`](docs/prd.md) | §3.1 文档格式；§5.1 上传格式；§5.4 删 GET 验收；§7.1 通信存储改为「REST + WS，无持久化」；§6 断连行为 |
| [`VIBECODING.md`](VIBECODING.md) | P1 路径去掉 mongo/repository；frontend 去掉 router |

ADR-001（Mongo vs PG）保留作历史决策，标注「MVP v2 暂不引入 DB」。

---

## 若必须 1 天（在 v2 基础上再砍）

v2 已去掉 Mongo 与两格式，1 天仍可按优先级：

1. ASR 实跑 → 仅 MockLLM + 文档 `.txt` 路径演示 — 省 2h
2. 4 路 LLM → 1 次调用返回全 JSON，WS 拆 4 个 partial — 省 2h
3. pytest → 仅 `test_pipeline.py` — 省 0.5h

---

## 实施顺序（确认后执行）

1. **同步 docs**（Mongo、格式、router、GET API）
2. **Day1 上午**：骨架 + domain + TaskManager + pipeline 五文件 + MockLLM
3. **Day1 下午**：REST/WS + transcript_parser（txt/srt）+ mock txt + pytest
4. **Day2 上午**：Vue 无 router + useMeetingStream
5. **Day2 下午**：OpenAI 实跑 + Prompt 微调 + 端到端演示

**成功标准（v2）**：[`docs/prd.md`](docs/prd.md) §5.1–5.3、§5.5 全绿；§5.4 仅保留 WS 流式序验收；导出 JSON 来自 `complete` 本地 state。
