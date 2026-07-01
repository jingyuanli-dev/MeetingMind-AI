# AI 编码文档索引

AI 编码时**只参考本文件列出的路径**。有疑问时以 `prd.md` + `architecture.md` + 子规格文档为准；plan-final、ADR 与 experiences 仅供人工追溯「当初为什么这么设计」，编码时不加载。

---

## P0 — 必读

| 路径 | 用途 |
| --- | --- |
| [`.cursor/rules/naming-structure.mdc`](.cursor/rules/naming-structure.mdc) | 命名规范（动宾结构、语义唯一） |
| [`.cursor/rules/code.mdc`](.cursor/rules/code.mdc) | 编码原则（YAGNI、最小 diff、复用现有模式） |
| [`docs/prd.md`](docs/prd.md) | 项目目标、用户流程、页面交互、验收标准、MVP 边界、Out of Scope |
| [`docs/architecture.md`](docs/architecture.md) | 系统分层、存储策略、技术栈概览、后端目录、安全摘要、术语与标识符 |
| [`docs/api-spec.md`](docs/api-spec.md) | REST / WebSocket 契约、Schema、错误码、环境变量 |
| [`docs/ui-spec.md`](docs/ui-spec.md) | Vue 组件树、布局、状态机、前端目录与依赖 |
| [`docs/pipeline-design.md`](docs/pipeline-design.md) | `extract_minutes()` 四阶段详细设计、MockLLM 测试契约 |

---

## P1 — 实现为准

| 路径 | 用途 |
| --- | --- |
| `frontend/` | Vue 3 单页 `MeetingView.vue`（`App.vue` 直挂，无 vue-router）、上传/结果组件、`useMeetingStream` |
| `frontend/src/services/meetingApi.ts` | REST 上传（仅 POST upload） |
| `backend/app/` | FastAPI 入口、REST/WS 路由、应用服务层 |
| `backend/app/pipeline/` | 会议纪要提取 workflow：`extract_minutes()` + 四阶段 + `extractors.py` |
| `backend/app/profiles/` | `scene_configs.py` + `software_dev.py` |
| `backend/app/services/` | `MinutesService`、`TaskManager`、ASR/LLM、TranscriptParser（无 DB/repository） |
| `data/mock_transcripts/` | pytest 与验收用 mock 转写 |

代码与文档冲突时，以**已实现代码**为准，并应同步更新 P0 文档。

---

## 明确排除（编码时不参考）

| 路径 | 原因 |
| --- | --- |
| [`docs/plan/plan-final.md`](docs/plan/plan-final.md) | 决策总参考与方案融合过程，非实现规格 |
| `docs/logs/adr/**` | 架构决策过程与方案对比，非实现规格 |
| `docs/experiences/**` | 讨论记录与评估过程 |
| `docs/plan/plan1.md` | 已被 plan-final 取代的原始方案 |
| `docs/plan/plan2.md` | 已被 plan-final 取代的原始方案 |
| `docs/plan/plan3.md` | 已被 plan-final 取代的原始方案 |

---

## 快速决策表

| 问题 | 查哪里 |
| --- | --- |
| MVP 做什么、不做什么 | `docs/prd.md` §7、§9 |
| 页面交互与验收标准 | `docs/prd.md` §4、§5 |
| 业务流程与场景规则 | `docs/prd.md` §3 |
| WS 事件类型与 payload | `docs/api-spec.md` §3 |
| MeetingMinutes Schema | `docs/api-spec.md` §4 |
| 术语与代码标识符 | `docs/architecture.md` §1.4 |
| API 路径与环境变量 | `docs/api-spec.md` §2、§6 |
| 错误码 | `docs/api-spec.md` §5 |
| 前端组件与状态机 | `docs/ui-spec.md` |
| Pipeline 四阶段设计 | `docs/pipeline-design.md` |
| 项目目录与文件路径 | `docs/architecture.md` §6（前端见 `ui-spec.md` §8） |
| 函数怎么命名 | `.cursor/rules/naming-structure.mdc` |
| 文档上传支持哪些格式 | `docs/api-spec.md` §2、§8（`.txt` / `.srt`） |
| 纪要存哪里 / 要不要 DB | `docs/architecture.md` §2（纯内存，无 MongoDB） |
| 为什么曾考虑 MongoDB | `docs/logs/adr/`（人工查阅，编码时不需要） |
| 方案融合与 V1 诊断背景 | `docs/plan/plan-final.md`（人工查阅，编码时不需要） |
