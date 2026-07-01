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
| `extractors.py` | 四路结构化提取 |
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
| `"partial_action_items"` | `partial_action_items` |
| `"partial_decisions"` | `partial_decisions` |

`MinutesService` 将 `on_progress` 桥接至 WebSocket 推送；Pipeline 本身不感知传输层。

### 2.2 `stage.progress` 分配

| stage.name | progress 范围 |
| --- | --- |
| `preprocessing` | 0–15 |
| `classifying` | 15–25 |
| `extracting` | 25–85（四 extractor 各 ~15） |
| `validating` | 85–100 |

ASR 阶段（`name: "asr"`）由 `MinutesService` 在 Pipeline 外推送，progress 0–100 独立计算。

### 2.3 异常传播

- Pipeline 内部未捕获异常 → `MinutesService` 捕获 → WS 推送 `error`（`pipeline_failed` 或具体 code）
- Validator 校验失败 → 重试 1 次对应 extractor → 仍失败则抛 `PipelineValidationError` → WS `error`（`pipeline_failed`）

---

## 3. 阶段 1 — `preprocess_transcript.py`

| 项 | 设计 |
| --- | --- |
| 输入 | 原始转写字符串（ASR 或 TranscriptParser 输出） |
| 输出 | `PreprocessedTranscript(text: str, speakers: list[str], chunks: list[str])` |
| 清洗 | 去 BOM、统一换行、合并连续空行、trim |
| 说话人 | 识别 `[Name]:` / `Name：` 前缀；无法识别则 `speaker=None` |
| 分块 | MVP：`MAX_CHARS=12000`；超长调用 `ChunkSummarizer` stub（截断 + log）；分块边界优先段落 |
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

四路 **串行** extractor（MVP），每完成一路推送对应 `partial_*`：

| 函数 | LLM 输出 JSON 键 | partial 事件 | progress 增量 |
| --- | --- | --- | --- |
| `extract_participants` | `participants[]` | `partial_participants` | +~15 |
| `extract_key_points` | `key_points[]` | `partial_key_points` | +~15 |
| `extract_action_items` | `action_items[]` | `partial_action_items` | +~15 |
| `extract_decisions` | `decisions[]` | `partial_decisions` | +~15 |

### 5.1 Prompt 模板结构

每条 extractor 的 system prompt 由三部分拼接：

```
{scene_prompt}          # 来自 SceneConfig.prompt_template
{industry_addon}        # 来自 software_dev.get_prompt_addon()
{json_schema_instruction}
```

user prompt：

```
{transcript_chunk}      # PreprocessedTranscript.chunks 逐块或合并
```

**`original_content` 要求**：Prompt 明确要求 LLM 引用原文子串填入各实体的 `original_content` 字段。

### 5.2 LLM 调用

```python
result = await llm.chat_json(system_prompt, user_prompt)
# → dict，经 Pydantic 局部模型校验（Participant / DiscussionPoint / ActionItem / Decision）
```

### 5.3 场景权重提示（`OutputProfile`）

| 场景 | 提取侧重 |
| --- | --- |
| `progress_sync` | 强调 `action_items`、阻塞点 |
| `tech_review` | 强调 `decisions`；区分 `proposed` / `confirmed` |
| `general` | 四块平衡输出 |

权重通过 `scene_prompt` 片段注入，非运行时参数切换。

### 5.4 进度回调

每 extractor 开始/完成时：

```python
on_progress("stage", {"name": "extracting", "progress": current_progress})
on_progress("partial_<block>", {<block>_array})
```

---

## 6. 阶段 4 — `merge_and_validate.py`

| 项 | 设计 |
| --- | --- |
| 合并 | 四路结果 + `scene_id` + `industry` → `MeetingMinutes` |
| Schema 校验 | Pydantic v2 `MeetingMinutes.model_validate` |
| 场景校验矩阵 | 见 §7.2 `OutputProfile` 可执行规则 |
| `original_content` | `NLIValidator` stub：子串包含检查（case-insensitive） |
| owner 对齐 | `action_items.owner` 与 `participants.name` 模糊匹配（可选 warning，不阻断） |
| 重试 | 校验失败 → 将错误信息注入 Prompt 重调**失败字段对应 extractor** 1 次 |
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
    min_action_items: int = 0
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
| `progress_sync` | `emphasize_blockers=True`，`min_action_items≥1` | 阻塞项、待办、站会进度 |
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

pytest 环境下 `ASR_PROVIDER=mock`；MockLLM 按输入关键词返回固定 JSON，确保 `test_pipeline.py` 可验收三份 mock 转写。

### 8.1 匹配规则

| 转写关键词 / 文件 | 分类结果 | 固定返回特征 |
| --- | --- | --- |
| `progress_sync.txt` 或含「站会/阻塞/sprint」 | `progress_sync` | `action_items` 非空，含阻塞描述 |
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
| `test_pipeline.py::test_progress_sync` | `data/mock_transcripts/progress_sync.txt` | `scene_id=="progress_sync"`，`len(action_items)>=1` |
| `test_pipeline.py::test_tech_review` | `data/mock_transcripts/tech_review.txt` | `scene_id=="tech_review"`，`len(decisions)>=1` |
| `test_pipeline.py::test_general_fallback` | `data/mock_transcripts/general_mixed.txt` | `scene_id=="general"`，四块非空 |

`MockASR` / `MockLLM` 仅在 pytest 环境启用，生产走 OpenAI API。

### 8.4 MockASR 契约

pytest 环境下 `ASR_PROVIDER=mock` 时，`ASRService.transcribe(audio_path)` 由 MockASR 实现：

| 项 | 约定 |
| --- | --- |
| 输入 | REST 上传落盘的音频文件路径（与真实 Whisper 相同签名） |
| 输出 | 固定转写文本字符串 |
| 文本来源 | 优先读 `data/mock_transcripts/` 下与测试用例对应的 fixture；或读同目录 **同名 `.txt` companion**（如 `uploads/xxx.wav` → 读 `xxx.txt`）；无 companion 时返回内置默认短文本 |
| 进度 | 推送 `stage(asr, progress=0)` → 转写完成 → `stage(asr, progress=100)`（两步，无中间假进度） |
| 接口 | 与 `ASRService.transcribe(audio_path, on_progress?)` 一致；`on_progress` 可选回调 |

MockASR **不**调用 OpenAI；与 MockLLM 配合完成 `test_api.py` / `test_pipeline.py` 全链路验收。

---

## 9. 与 Stub 模块的边界

以下 Stub 由 Pipeline 调用但 MVP 不实现细节（详见 [`architecture.md` §4.2](architecture.md#42-预留接口stub不实现细节)）：

| 模块 | MVP 行为 |
| --- | --- |
| `ChunkSummarizer` | 超长文本截断 + TODO 日志 |
| `NLIValidator` | 子串包含检查 |
| `FormalityAdapter` | 返回原 Prompt，注释预留 |

音频路径：`ASRService.transcribe()` → 文本 → `extract_minutes()`；文档路径：`TranscriptParser` → 跳过 ASR → `extract_minutes()`。
