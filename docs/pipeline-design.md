# MeetingMind-AI Pipeline 详细设计

> **`backend/app/pipeline/` 模块的可编码级设计。** 数据 Schema 见 [`api-spec.md`](api-spec.md) §4；WS 事件与 `ProgressCallback` 契约见 [`api-spec.md`](api-spec.md) §3；系统目录见 [`architecture.md`](architecture.md) §6。

---

## 1. 模块总览

路径权威：`backend/app/pipeline/` 五文件 + `backend/app/profiles/scene_configs.py` + `backend/app/profiles/software_dev.py`。

```mermaid
flowchart LR
    Entry[extract_minutes.py] --> Pre[preprocess_transcript.py]
    Pre --> Cls[classify_scene.py]
    Cls --> Ext[extractors.py]
    Ext --> Merge[merge_and_validate.py]
    SC[scene_configs.py] -.-> Cls
    SC -.-> Ext
    SC -.-> Merge
    IND[software_dev.py] -.-> Ext
    LLM[llm_client.py] -.-> Cls
    LLM -.-> Ext
```

| 文件 | 职责 |
| --- | --- |
| `extract_minutes.py` | 编排入口，串联四阶段 |
| `preprocess_transcript.py` | 清洗、说话人解析、分块 |
| `classify_scene.py` | 场景分类与路由 |
| `extractors.py` | 统一 JSON 结构化提取 |
| `merge_and_validate.py` | 合并、Schema 校验、重试 |

---

## 2. 编排入口 `extract_minutes()`

```python
async def extract_minutes(
    transcript: str,
    *,
    scene: str | None = None,          # 用户手动指定，跳过自动分类
    industry: str = "software_dev",
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> MeetingMinutes
```

### 2.1 `ProgressCallback` 协议

```python
ProgressCallback = Callable[[str, dict], None]
# 签名：(event: str, payload: dict) -> None
```

事件名与 [`api-spec.md` §3](api-spec.md#3-websocket) WS 事件**一一对应**：

| 回调 event | WS event |
| --- | --- |
| `"stage"` | `stage` |
| `"classified_scene"` | `classified_scene` |
| `"partial_participants"` | `partial_participants` |
| `"partial_key_points"` | `partial_key_points` |
| `"partial_todo_list"` | `partial_todo_list` |
| `"partial_decisions"` | `partial_decisions` |

`MinutesService` 将 `on_progress` 桥接至 WebSocket 推送；Pipeline 本身不感知传输层。

### 2.2 `stage.progress` 分配

| stage.name | progress 范围 |
| --- | --- |
| `preprocessing` | 0–15 |
| `classifying` | 15–25 |
| `extracting` | 25–85（单次/Map-Reduce 提取阶段） |
| `validating` | 85–100 |

### 2.3 异常传播

- Pipeline 内部未捕获异常 → `MinutesService` 捕获 → WS 推送 `error`（`pipeline_failed` 或具体 code）
- Validator 校验失败 → `extract_fields` 字段级重提取（带修正指令）→ 最多 `MAX_VALIDATION_RETRIES` 轮 → 仍失败则抛 `PipelineValidationError` → WS `error`（`pipeline_failed`）

---

## 3. 阶段 1 — `preprocess_transcript.py`

| 项 | 设计 |
| --- | --- |
| 输入 | 原始转写字符串（`parse_transcript` 输出；SRT 含时间轴，在此阶段结构化解析） |
| 输出 | `PreprocessedTranscript(utterances, text, speakers, chunks)`；`utterances` 为主数据，`text`/`speakers`/`chunks` 派生 |
| SRT 解析 | 按块读取序号 / 时间轴 / 对白；非法块 warning 跳过 |
| 发言合并 | 同一说话人连续 cue/行合并为一条 utterance；无说话人前缀续接上条 |
| 去噪 | 子句级剥离 `FILLER_WORDS`（嗯/啊/就是说等）；「这个/那个」仅边界剥离，保留「这个模块」类短语 |
| 说话人 | 识别 `[Name]:` / `Name：` 前缀；无法识别则 `speaker=None` |
| JSON | `serialize_utterances_json()` 输出 `[{"speaker","text"}]`；MVP extractor 仍消费派生 `chunks[0]` 文本 |
| 分块 | `MAX_CHARS=12000`；按 utterance 边界累加分块；单条超长整段保留 + warning |
| 回调 | `on_progress("stage", {"name": "preprocessing", "progress": N})` |

---

## 4. 阶段 2 — `classify_scene.py`

| 项 | 设计 |
| --- | --- |
| 优先级 | 用户指定 `scene` > 规则/关键词 > LLM 二分类 > 低置信回退 `general` |
| 规则表（MVP） | `progress_sync`：关键词「进度/阻塞/sprint/站会」；`tech_review`：「评审/方案/架构/技术选型」 |
| LLM 分类 | 可选；返回 `{scene_id, confidence}`；阈值 `CONFIDENCE_THRESHOLD=0.7` |
| 输出 | `SceneClassification(scene_id, confidence, source: "user"\|"rule"\|"llm")` |
| 回调 | `classified_scene` + `stage(classifying)` |

用户手动指定时：`source="user"`，`confidence=1.0`，跳过规则与 LLM。

---

## 5. 阶段 3 — `extractors.py`

**统一 JSON 提取**（见 [ADR-P002](../logs/adr/pipeline/002-unified-extraction-vs-four-way.md)）：单次 LLM 调用产出完整 JSON（`participants`、`key_points`、`todo_list`、`decisions`），解析后按字段推送四路 `partial_*`（**伪 partial**：前端契约不变，非四次 LLM 调用）。

| 函数 | 职责 |
| --- | --- |
| `extract_meeting_minutes` | 主提取入口；单 chunk 一次 LLM；多 chunk Map-Reduce |
| `extract_fields` | 校验失败后的字段级重提取（仅重生成失败字段，其余 frozen） |

### 5.1 单 chunk 路径

```
extract_meeting_minutes → _extract_from_llm → _parse_extract_response → _emit_partial_events ×4
```

### 5.2 多 chunk Map-Reduce

1. **Map**：各 chunk 并行 `_extract_from_llm`，每块合并后 `_emit_partial_events`（累积快照，增量 UX）
2. **Reduce**：`_extract_final` 对齐全文、去重、产出最终 JSON
3. 最终 `_emit_partial_events ×4`

### 5.3 Prompt 模板结构

system prompt 由以下部分拼接：

```
{scene_prompt}          # 来自 SceneConfig.prompt_template
{industry_addon}        # 来自 software_dev.get_prompt_addon()
{field_isolation}       # 字段边界隔离（替代旧四路 extractor）
{deadline_rules}        # 基准日期与截止时间规则
{json_schema_instruction}
```

user prompt：

```
{transcript_chunk}      # 单 chunk：PreprocessedTranscript.text；Map 阶段逐块
```

**`original_content` 要求**：Prompt 明确要求 LLM 引用原文子串填入各实体的 `original_content` 字段。

### 5.4 LLM 调用

```python
result = await llm.chat_json(system_prompt, user_prompt)
# → dict，经 Pydantic 局部模型校验（Participant / KeyPoint / TodoList / Decision）
```

### 5.5 场景权重提示（`OutputProfile`）

| 场景 | 提取侧重 |
| --- | --- |
| `progress_sync` | 强调 `todo_list`、阻塞点 |
| `tech_review` | 强调 `decisions`；区分 `proposed` / `confirmed` |
| `general` | 四块平衡输出 |

权重通过 `scene_prompt` 片段注入，非运行时参数切换。

### 5.6 进度回调

提取完成或 Map 阶段每块合并后：

```python
on_progress("stage", {"name": "extracting", "progress": current_progress})
on_progress("partial_<block>", {<block>_array})
```

字段级重试（`extract_fields`）完成后同样推送 `partial_*`，更新前端四卡。

---

## 6. 阶段 4 — `merge_and_validate.py`

| 项 | 设计 |
| --- | --- |
| 合并 | 统一提取结果 + `scene_id` + `industry` → `MeetingMinutes` |
| 结构校验 | Pydantic v2 `MeetingMinutes.model_validate`；`OutputProfile` 场景规则；`original_content` 子串检查 |
| 语义校验（规则） | 跨字段重复（key_points/decisions/todo_list）、决策 status 与措辞矛盾 |
| 语义校验（LLM） | 可选，`ENABLE_LLM_SEMANTIC_VALIDATION=true` 时启用；结构层通过后单次 LLM 质检 |
| owner 对齐 | `todo_list.owner` 与 `participants.name` 模糊匹配（warning，写入 `extra_info.validation_warnings`） |
| 重试 | 校验失败 → `extract_fields` 字段级重提取（仅重生成失败字段，其余 frozen）→ 最多 `MAX_VALIDATION_RETRIES` 轮 |
| 熔断 | 达最大重试仍失败 → `PipelineValidationError` → WS `error`（`pipeline_failed`） |
| 回调 | `stage(validating)` → 返回最终 `MeetingMinutes` |

---

## 7. Profiles 耦合

### 7.1 模块接口

| 模块 | 接口 | Pipeline 用法 |
| --- | --- | --- |
| `scene_configs.py` | `get_scene_config(scene_id) -> SceneConfig` | 分类后取 Prompt + `OutputProfile` |
| `software_dev.py` | `get_prompt_addon(industry) -> str` | 注入 extractor system prompt |

### 7.2 数据模型

```python
class OutputProfile(BaseModel):
    require_decisions: bool = False
    min_todo_items: int = 0
    emphasize_blockers: bool = False
    decision_status_distinction: bool = False

class SceneConfig(BaseModel):
    scene_id: str
    prompt_template: str
    output_profile: OutputProfile
```

### 7.3 三场景配置对照表

| 场景 ID | `OutputProfile` 要点 | Prompt 侧重 |
| --- | --- | --- |
| `progress_sync` | `emphasize_blockers=True`，`min_todo_items≥1` | 阻塞项、待办、站会进度 |
| `tech_review` | `require_decisions=True`，`decision_status_distinction=True` | 方案对比、决策结论、提议 vs 已定 |
| `general` | 各字段默认，平衡型校验 | 通用纪要，四块均衡 |

未知 `scene_id` → 回退 `general` 配置。

### 7.4 行业扩展 — `software_dev.py`

MVP 内置：

- **术语**：阻塞项、联调、上线、回滚、PR、Review、sprint、站会
- **角色词表**：产品经理、前端、后端、测试、运维、架构师
- **待办模式**：识别「谁 + 什么时候 + 做什么」

`get_prompt_addon("software_dev")` 返回术语与角色词表片段；其他 industry 抛 `NotImplementedError` 或 fallback。

---

## 8. 测试契约 — MockLLM

pytest 环境下 `LLM_PROVIDER=mock`；MockLLM 按输入关键词返回固定 JSON，确保 `test_pipeline.py` 可验收三份 mock 转写。

### 8.1 匹配规则

| 转写关键词 / 文件 | 分类结果 | 固定返回特征 |
| --- | --- | --- |
| `progress_sync.txt` 或含「站会/阻塞/sprint」 | `progress_sync` | `todo_list` 非空，含阻塞描述 |
| `tech_review.txt` 或含「评审/架构/方案」 | `tech_review` | `decisions` 非空，含 `status` |
| `general_mixed.txt` 或其他 | `general`（低置信回退） | 四块均有条目，平衡输出 |

### 8.2 MockLLM 接口

```python
class MockLLM:
    async def chat_json(self, system: str, user: str) -> dict:
        # 按 user 文本关键词分支返回预置 JSON
        ...
```

### 8.3 验收用例

| 测试文件 | 输入 | 断言 |
| --- | --- | --- |
| `test_pipeline.py::test_progress_sync` | `data/mock_transcripts/progress_sync.txt` | `scene_id=="progress_sync"`，`len(todo_list)>=1` |
| `test_pipeline.py::test_tech_review` | `data/mock_transcripts/tech_review.txt` | `scene_id=="tech_review"`，`len(decisions)>=1` |
| `test_pipeline.py::test_general_fallback` | `data/mock_transcripts/general_mixed.txt` | `scene_id=="general"`，四块非空 |

`MockLLM` 仅在 pytest 环境启用，生产走 OpenAI API。

### 8.4 MockLLM 契约

pytest 环境下 `LLM_PROVIDER=mock` 时启用 `MockLLM`：按输入关键词返回固定 JSON，不调用 OpenAI API。配合 `test_api.py` / `test_pipeline.py` 完成全链路验收。

---

## 9. 与 Stub 模块的边界

以下 Stub 由 Pipeline 调用但 MVP 不实现细节（详见 [`architecture.md` §4.2](architecture.md#42-预留接口stub不实现细节)）：

| 模块 | MVP 行为 |
| --- | --- |
| `ChunkSummarizer` | 超长文本截断 + TODO 日志 |
| `NLIValidator` | 子串包含检查 |
| `FormalityAdapter` | 返回原 Prompt，注释预留 |

转写路径：`parse_transcript()` → `preprocess_transcript(source_format)`（SRT 剥离时间轴）→ `extract_minutes()`。
