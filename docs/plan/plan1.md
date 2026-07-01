# MeetingMind-AI V2 面试构建系统方案

## 目标

将 V1「单次 LLM + 通用 Prompt → JSON」升级为 **场景分类路由、multi-agent 编排、可验证** 的 V2 架构，并在本地用 Mock 数据跑通 Demo。

```mermaid
flowchart LR
    subgraph v1 [V1]
        T1[转写文本] --> LLM1[单次LLM] --> J1[JSON]
    end

    subgraph v2 [V2]
        T2[转写文本] --> Pre[预处理] --> Route[场景识别]
        Route --> E1[参会人提取]
        Route --> E2[讨论要点]
        Route --> E3[待办事项]
        Route --> E4[决策结论]
        E1 --> Merge[合并校验]
        E2 --> Merge
        E3 --> Merge
        E4 --> Merge
        Merge --> Out[结构化纪要]
    end
```

---

## 项目结构

```
MeetingMind-AI/
├── README.md                 # 项目入口、快速运行、V1→V2 摘要
├── docs/
│   ├── 01-scenario-analysis.md   # Task 01
│   ├── 02-v1-diagnosis.md        # Task 02
│   ├── 03-v2-design.md           # Task 03
│   └── 05-future-optimizations.md # Task 05
├── requirements.txt
├── meetingmind/
│   ├── __init__.py
│   ├── models.py             # Pydantic 输出 schema
│   ├── preprocessor.py       # 文本清洗、说话人分段
│   ├── classifier.py         # 会议场景识别（规则 + Mock）
│   ├── extractors/           # 分任务提取器
│   │   ├── participants.py
│   │   ├── discussion.py
│   │   ├── action_items.py
│   │   └── decisions.py
│   ├── pipeline.py           # 编排主流程
│   ├── llm/
│   │   ├── base.py           # LLM 抽象接口
│   │   └── mock.py           # Mock 实现（Demo 用）
│   └── prompts/              # 场景化 Prompt 模板
│       ├── base.py
│       └── templates.py
├── data/
│   └── mock_transcripts/     # 3 类场景样例
│       ├── standup.txt
│       ├── decision_review.txt
│       └── brainstorm.txt
├── demo.py                   # CLI Demo 入口
└── tests/
    └── test_pipeline.py      # 基础集成测试
```

技术选型：**Python 3.10+**、**Pydantic v2**（结构化输出与校验）、**无外部 LLM 依赖的 Mock 层**（面试 Demo 可离线运行；预留 OpenAI 兼容接口便于后续接入真实 API）。

---

## Task 01：需求场景分析（[`docs/01-scenario-analysis.md`](../01-scenario-analysis.md)）

覆盖至少 4 类典型会议，分析 V1 通用 Prompt 在各场景下的问题：

| 场景 | 特点 | V1 易出问题 |
|------|------|-------------|
| **每日站会 (Standup)** | 短、节奏快、待办为主 | 讨论要点与待办混淆；角色信息缺失 |
| **决策评审 (Decision Review)** | 结论明确、有争议点 | 决策与「讨论中」未区分；遗漏反对意见 |
| **头脑风暴 (Brainstorm)** | 发散、无明确结论 | 强行产出「决策」；待办负责人模糊 |
| **跨部门协调 (Cross-team)** | 多人、职责交叉 | 参会人角色推断错误；截止时间表述口语化 |

文档还将补充：**长会议**（超上下文窗口）、**低质量转写**（无说话人标签、口误）、**混合语言** 等边界场景。

---

## Task 02：V1 架构诊断（[`docs/02-v1-diagnosis.md`](../02-v1-diagnosis.md)）

基于 V1 伪代码逐条诊断：

```python
# V1 核心模式
response = llm.chat(model="gpt-4o", prompt=prompt, temperature=0.3)
return json.loads(response)
```

**六大局限：**

1. **单点失败**：一次调用承担 4 类异构抽取，任务互相干扰，JSON 易 malformed
2. **无场景适配**：同一 Prompt 无法区分站会 vs 决策会，输出结构僵化
3. **上下文瓶颈**：长转写无法完整输入，无分块与跨块合并策略
4. **无结构化约束**：依赖 `json.loads`，缺字段/类型错误无自愈
5. **信息可信度低**：负责人、截止时间从口语推断，无置信度或「待确认」标记
6. **不可观测**：无中间步骤日志，难以调试 Prompt 或做 A/B 对比

---

## Task 03：V2 改进方案（[`docs/03-v2-design.md`](../03-v2-design.md)）

### 核心设计原则

- **分而治之**：4 个专用 Extractor，各用场景化 Prompt + 独立 Schema
- **先路由后提取**：Classifier 识别 `standup | decision | brainstorm | general`，动态调整 Prompt 权重与输出规则
- **预处理标准化**：清洗噪声、解析 `[Speaker]:` 说话人格式、可选分块（>8k 字符时按说话人段落 chunk）
- **Schema 驱动输出**：Pydantic 模型强制校验；校验失败时 Mock/真实 LLM 可重试一次
- **可插拔 LLM**：`LLMProvider` 抽象，`MockLLM` 用于 Demo，`OpenAILLM` 预留接口

### 输出 Schema（[`meetingmind/models.py`](../../meetingmind/models.py)）

```python
class Participant(BaseModel):
    name: str
    role: str | None = None
    confidence: float = 1.0

class ActionItem(BaseModel):
    description: str
    owner: str | None = None
    due_date: str | None = None  # ISO 或原文保留
    status: Literal["confirmed", "tentative"] = "tentative"

class MeetingMinutes(BaseModel):
    meeting_type: str
    participants: list[Participant]
    key_points: list[str]
    action_items: list[ActionItem]
    decisions: list[str]
    metadata: dict  # source, chunks, processing_time
```

### 会议纪要提取 workflow（[`meetingmind/pipeline.py`](../../meetingmind/pipeline.py)）

```mermaid
sequenceDiagram
    participant User
    participant Workflow as MinutesWorkflow
    participant Pre as Preprocessor
    participant Cls as Classifier
    participant Ext as Extractors
    participant Val as Validator

    User->>Workflow: transcript
    Workflow->>Pre: clean_and_segment
    Pre-->>Workflow: segments
    Workflow->>Cls: classify
    Cls-->>Workflow: meeting_type
    par parallel_extract
        Workflow->>Ext: participants
        Workflow->>Ext: discussion
        Workflow->>Ext: action_items
        Workflow->>Ext: decisions
    end
    Ext-->>Workflow: partial_results
    Workflow->>Val: merge_and_validate
    Val-->>User: MeetingMinutes JSON
```

**场景化 Prompt 差异示例：**
- `standup`：强调 action_items，decisions 可为空
- `decision`：强调 decisions，要求区分「已决定」vs「待决`
- `brainstorm`：key_points 为主，action_items 仅提取明确指派项

---

## Task 04：Demo 实现

### Mock 数据（[`data/mock_transcripts/`](../../data/mock_transcripts/)）

准备 3 份中文转写文本（各 500–1500 字），含说话人标签，分别对应 standup / decision / brainstorm，内置可解析的参会人、待办、决策线索。

### MockLLM（[`meetingmind/llm/mock.py`](../../meetingmind/llm/mock.py)）

不调用真实 API；根据 **extractor 类型 + meeting_type + transcript 关键词** 返回符合 Schema 的 JSON。保证 Demo 离线、可重复、输出稳定。

### CLI Demo（[`demo.py`](../../demo.py)）

```bash
pip install -r requirements.txt
python demo.py --transcript data/mock_transcripts/decision_review.txt
python demo.py --all   # 跑全部 mock 样例
```

输出：终端打印格式化 JSON + 简要 Markdown 纪要摘要。

### 最小测试（[`tests/test_pipeline.py`](../../tests/test_pipeline.py)）

- 3 份 mock transcript 均能跑通 pipeline
- 输出通过 Pydantic 校验
- `action_items` 至少 1 条含 owner 或 due_date（decision 场景）

---

## Task 05：更多优化（[`docs/05-future-optimizations.md`](../05-future-optimizations.md)）

文档方向（不全部实现，体现架构视野）：

1. **RAG / 历史纪要**：关联过往会议，避免重复待办
2. **Human-in-the-loop**：低置信度字段人工确认 UI
3. **流式处理 + Map-Reduce**：超长会议分块提取再合并去重
4. **Speaker diarization 集成**：对接外部说话人分离服务（输入仍为转写文本）
5. **评估体系**：Golden set + 字段级 F1（participant recall、action item precision）
6. **成本优化**：小模型做分类/预处理，大模型仅用于复杂决策抽取
7. **多模态**：接入 PPT/白板 OCR 作为补充上下文
8. **导出集成**：Notion / 飞书 / Jira 待办同步

---

## README 要点（[`README.md`](../../README.md)）

- 一句话说明 V2 相对 V1 的改进
- 5 个 Task 文档索引
- 安装与 Demo 运行命令
- 架构图（引用 docs/03）
- 如何切换 Mock → 真实 LLM（环境变量 `OPENAI_API_KEY` + 配置）

---

## 实现顺序

1. 搭建项目骨架 + `models.py` + `requirements.txt`
2. 编写 Task 01–03、05 四份文档（内容与代码设计对齐）
3. 实现 `preprocessor` → `classifier` → `extractors` → `pipeline`
4. 实现 `MockLLM` + 3 份 mock 转写
5. 实现 `demo.py` + 基础测试
6. 完善 README

---

## 依赖

```
pydantic>=2.0
# 可选，真实 LLM 时启用
# openai>=1.0
```

Demo 阶段仅依赖 `pydantic`；`pytest` 用于测试（可写入 `requirements-dev.txt` 或 README 可选安装说明）。
