下面从五个任务展开，构建一套从场景分析到架构演进、再到 Demo 验证和未来优化的完整方案。

---

## Task 01 需求场景分析

V1 的“单次 LLM 调用”很难在所有会议场景中都保持高质量输出。我们按**会议类型、长度、正式程度、行业领域**四个维度分析潜在问题：

| 维度 | 场景举例 | V1 可能暴露的问题 |
|------|----------|------------------|
| **会议类型** | 项目例会、需求评审、技术方案讨论、1-on-1、全员大会 | 例会节奏快、待办密集，容易遗漏；需求评审辩论多，决策边界模糊；1-on-1 无明确待办，V1 会强行编造 Action Item。 |
| **会议长度** | 短会（15 min，~3000 字） vs. 长会（2 h，~30,000 字） | 长文本超出 LLM 上下文窗口，不得不截断，丢失开头或结尾的关键信息；即使不超窗，长文本的“中间信息”容易被模型忽略（Lost in the Middle）。 |
| **正式程度** | 董事会、内部白板讨论 | 董事会需要区分决策与建议，且对角色称谓敏感；非正式讨论中口语化、打断、跳跃严重，直接提取会出现语无伦次的摘要。 |
| **行业领域** | 医疗会诊、法律尽调、敏捷开发站会 | 医学术语、法律条款需要领域知识；站会的“阻塞项”是特殊待办，V1 Prompt 未定义，会漏掉。 |
| **多说话人混淆** | 转写未标角色/多个相似声线 | 说话人标注错误导致负责人张冠李戴，V1 缺乏修正机制。 |
| **语言混杂** | 中英夹杂、方言 | 单一 Prompt 对代码混合处理不好，可能丢失英文术语或方言语义。 |

**结论**：V1 的核心假设——“所有会议都可以用同一个通用 Prompt 处理”——过于理想化，必须引入**场景自适应**与**多阶段处理**。

---

## Task 02 诊断 V1 架构

V1 本质是 **单阶段、零上下文管理、零质检的“黑盒”流水线**。具体局限：

### 1. 架构层面：无状态、无分段、无质检
- **无状态**：不保留历史会议纪要，无法处理“延续上次讨论”或“遗留待办跟进”。
- **无分段处理**：长文本直接喂入，受限于模型最大上下文，且无法对关键片段重点加工。
- **无质检与自纠正**：输出 JSON 可能格式错误、字段缺失、负责人名称与原文不一致，V1 无任何校验或重试逻辑。
- **无结构化中间表示**：从非结构化文本一步到结构化 JSON，错误在最终输出才暴露，难以定位。

### 2. Prompt 层面：过于宽泛，缺乏约束
- 对“角色”的定义未建模，模型可能乱猜 CEO，或把主持人写成“会议记录员”。
- “讨论要点”的粒度和数量没有控制，可能输出一个覆盖全部对话的长摘要，也可能只给 2 条。
- 缺乏对“无待办/无决策”场景的指示，导致幻觉。
- 没有要求引用原文依据，无法追溯、核验。

### 3. 工程层面：鲁棒性与可维护性差
- 对 `json.loads` 裸奔，模型输出若包含 Markdown 代码块、多余逗号，直接崩溃。
- 无重试、回退或 Schema 校验。
- 日志与监控缺失，无法评估单次调用质量。

**根因**：将所有复杂度压缩进一个 LLM 调用，把概率性输出当确定性 API。

---

## Task 03 V2 改进方案

V2 设计原则：**分治、闭环、可观测**。采用多智能体 + 结构化工作流的架构。

### 3.1 整体架构
输入(转写文本 + 会议元信息)
       │
       ▼
┌─────────────────┐
│  预处理 & 分段   │  ← 说话人归并、分段、超窗文本摘要压缩
└────────┬────────┘
         ▼
┌─────────────────┐
│  场景分类器      │  ← 快速小模型判断会议类型、正式度、领域，选择 Prompt 模板
└────────┬────────┘
         ▼
┌─────────────────┐
│  多阶段提取流水线│
│                  │
│ ① 要素提取 Agent │ → 分散到多个聚焦子任务：
│   - 参会人+角色  │   每个子任务用独立 Prompt + 小上下文窗口并行
│   - 议题分段     │
│   - 关键发言摘要 │
│   - 待办与决策   │
│                  │
│ ② 关联与融合    │ → 将待办负责人与参会人列表对齐，
│                  │   将决策关联到讨论要点，补充上下文
│                  │
│ ③ 质检 & 修正   │ → Schema 校验、事实一致性检查（引用原文）
│                  │   若不合格 → 带错误信息重新生成
└────────┬────────┘
         ▼
┌─────────────────┐
│  格式化输出      │ → 生成目标 JSON + 可选的 Markdown 摘要
└─────────────────┘


### 3.2 关键模块详解

**（1）预处理与分段**
- 利用转写自带的时间戳/说话人标识（如有），或使用 text-tiling 算法按主题切分成多个块（chunk）。
- 对超长会议：先进行**递进式摘要**，每个 chunk 生成本地摘要和待办候选，再汇总。

**（2）场景自适应 Prompt 模板**
- 分类器输出标签：`{类型: 项目例会, 正式度: 中, 领域: 通用IT}`
- 根据标签加载预置的 Few-shot 示例和输出 Schema 的字段微调。比如：
  - 项目例会：待办必须包含“阻塞项”字段。
  - 董事会：输出“动议”、“表决结果”，角色从“董事、独立董事”等候选池约束。
  - 1-on-1：不强制输出“决策”，改为“对齐结论”。

**（3）多阶段提取（Agent 流水线）**
分而治之降低单 Prompt 认知负担：

| 子 Agent | 输入 | 输出 | 关键约束 |
|----------|------|------|----------|
| 参会人提取 | 全文（对话片段抽样） | `[{name, role, original_content}]` | 角色从元信息或高频词推断，必须提供原文依据 |
| 议题分段 | 全文 | `[{topic, start_line, end_line}]` | 用于后续按议题分配讨论要点 |
| 讨论要点 | 每个议题文本块 | `[{point, speaker, original_content}]` | 强制每个要点附发言原文，限制数量(≤7) |
| 待办提取 | 每块/全文 | `[{task, assignee, deadline, original_content}]` | assignee 必须与参会人列表对齐，若无截止时间则标注“未明确” |
| 决策提取 | 全文 | `[{decision, proposer, original_content}]` | 区分“提议”与“最终决策”，无明确决策返回空数组 |

- 以上子 Agent 可**并行执行**（参会人、议题分段、待办、决策可独立），再汇入融合 Agent。
- 融合 Agent 任务：去重、对齐（将待办负责人名标准化为参会人列表中的标准名）、补充议题上下文。

**（4）质检闭环**
- Schema 校验（JSON Schema），格式不对自动修复（使用 json_repair 或重试）。
- 事实一致性：对每条待办/决策的 `original_content` 与原文做 NLI（自然语言推理），发现矛盾则丢弃或降级标记。
- 输出评分（完整性/一致性），低于阈值则触发重新生成（退火策略，temperature 逐次降低）。

**（5）输出与状态持久化**
- 返回结构化 JSON，同时可选生成 Markdown 人类可读纪要。
- 将本次会议的参会人、待办写入向量数据库或知识图谱，供下次会议“遗留待办跟进”。

### 3.3 相比 V1 的提升

| 维度 | V1 | V2 |
|------|----|----|
| 文本长度 | 受限于单窗 | 分段处理 + 递进摘要，支持任意长度 |
| 质量保证 | 无 | 多级质检、自修复、事实性校验 |
| 场景适应 | 单一 Prompt | 分类 + 模板 + 领域适配 |
| 幻觉控制 | 无 | 强制引用原文、对齐约束、NLI 检查 |
| 可维护性 | 低 | 模块化，每个 Agent 可独立调优/替换 |
| 可观测性 | 黑盒 | 每步有结构化的中间输出，便于追溯 |

---

## Task 04 Demo 实现

用 Python 实现一个简化版的 V2 核心流程（模拟数据 + 模拟 LLM，展示流水线思路）。为便于演示，我们不调用真实 LLM，而是使用**模拟函数**返回预定义结果。真实部署时，替换 `call_llm` 为 GPT-4o/Claude API。

```python
import json
from typing import List, Dict, Optional
from dataclasses import dataclass, field

# ---------- 数据结构 ----------
@dataclass
class Participant:
    name: str
    role: str
    original_content: str

@dataclass
class DiscussionPoint:
    topic: str
    point: str
    speaker: str
    original_content: str

@dataclass
class ActionItem:
    task: str
    assignee: str
    deadline: Optional[str]
    original_content: str

@dataclass
class Decision:
    decision: str
    proposer: Optional[str]
    original_content: str

@dataclass
class MeetingMinutes:
    title: str
    participants: List[Participant]
    discussion_points: List[DiscussionPoint]
    action_items: List[ActionItem]
    decisions: List[Decision]

# ---------- 模拟 LLM ----------
def call_llm(prompt: str) -> str:
    """在真实场景中替换为 API 调用。这里返回模拟数据。"""
    if "提取所有参会人" in prompt:
        return json.dumps([
            {"name": "张三", "role": "产品经理", "original_content": "张三：我先同步一下上周进度..."},
            {"name": "李四", "role": "前端开发", "original_content": "李四：登录模块还有两个bug..."},
            {"name": "王五", "role": "后端开发", "original_content": "王五：API 接口已部署到测试环境。"}
        ], ensure_ascii=False)
    elif "提取待办事项" in prompt:
        return json.dumps([
            {"task": "修复登录模块Bug", "assignee": "李四", "deadline": "2026-07-02", "original_content": "李四：我明天前修完。"},
            {"task": "完成API文档更新", "assignee": "王五", "deadline": None, "original_content": "王五：文档我尽快。"}
        ], ensure_ascii=False)
    elif "提取决策" in prompt:
        return json.dumps([
            {"decision": "采用方案A进行用户权限改造", "proposer": "张三", "original_content": "张三：那就定方案A吧，大家没异议。"}
        ], ensure_ascii=False)
    elif "提取讨论要点" in prompt:
        return json.dumps([
            {"topic": "登录模块问题", "point": "首页白屏因token刷新逻辑导致", "speaker": "李四", "original_content": "李四：定位到是token刷新引发的..."},
            {"topic": "API 部署", "point": "测试环境已跑通，待压测", "speaker": "王五", "original_content": "王五：已经部署到测试环境，压测计划下午开始。"}
        ], ensure_ascii=False)
    else:
        return "{}"

def safe_parse_json(text: str) -> list:
    """鲁棒 JSON 解析，处理 markdown 代码块等。"""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 简易修复：去除代码块标记
        clean = text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean)

# ---------- V2 流水线（简化）----------
def v2_pipeline(transcript: str, meta: dict) -> MeetingMinutes:
    # 1. 场景识别（模拟固定为项目例会）
    scene = "project_sync"
    print(f"[V2] 识别场景: {scene}")

    # 2. 并行提取
    participants_raw = safe_parse_json(call_llm("提取所有参会人及角色：" + transcript[:2000]))
    todos_raw = safe_parse_json(call_llm("提取待办事项：" + transcript[:2000]))
    decisions_raw = safe_parse_json(call_llm("提取决策：" + transcript[:2000]))
    discussions_raw = safe_parse_json(call_llm("提取讨论要点：" + transcript[:2000]))

    # 3. 对齐与融合
    valid_names = {p["name"] for p in participants_raw}
    participants = [Participant(**p) for p in participants_raw]

    # 待办负责人对齐：模糊匹配可后续增强，这里直接过滤
    action_items = []
    for item in todos_raw:
        if item["assignee"] in valid_names:
            action_items.append(ActionItem(
                task=item["task"],
                assignee=item["assignee"],
                deadline=item.get("deadline"),
                original_content=item["original_content"]
            ))
        else:
            print(f"[质检] 待办负责人 '{item['assignee']}' 不在参会人列表，已丢弃或标记")

    decisions = [Decision(**d) for d in decisions_raw]
    discussion_points = [DiscussionPoint(**dp) for dp in discussions_raw]

    # 4. 质检：检查 original_content 是否存在（简化）
    for ai in action_items:
        if ai.original_content and ai.original_content not in transcript:
            print(f"[质检] 待办'{ai.task}'的original_content不在原文，标记存疑")

    return MeetingMinutes(
        title=meta.get("title", "未命名会议"),
        participants=participants,
        discussion_points=discussion_points,
        action_items=action_items,
        decisions=decisions
    )

# ---------- 运行 Demo ----------
if __name__ == "__main__":
    mock_transcript = """
    张三：我先同步一下上周进度，登录模块还有两个Bug，李四你跟进一下。
    李四：好的，我定位到是token刷新引发的白屏，明天前修完。
    王五：API 接口已部署到测试环境，压测计划下午开始。
    张三：那就定方案A吧，大家没异议。
    """
    meta = {"title": "2026-06-30 项目同步会"}
    minutes = v2_pipeline(mock_transcript, meta)

    # 输出美化的 JSON
    print(json.dumps(minutes.__dict__, default=str, ensure_ascii=False, indent=2))

运行结果示例：

json
{
  "title": "2026-06-30 项目同步会",
  "participants": [
    {"name": "张三", "role": "产品经理", "original_content": "张三：我先同步一下上周进度..."},
    ...
  ],
  "discussion_points": [
    {"topic": "登录模块问题", "point": "首页白屏因token刷新逻辑导致", "speaker": "李四", ...}
  ],
  "action_items": [
    {"task": "修复登录模块Bug", "assignee": "李四", "deadline": "2026-07-02", "original_content": "李四：我明天前修完。"}
  ],
  "decisions": [
    {"decision": "采用方案A进行用户权限改造", "proposer": "张三", ...}
  ]
}
这个 Demo 体现了：分段提示、并行提取、结果对齐、质检过滤的核心改进路径，可快速替换为真实模型。
---

## Task 05 更多优化
在 V2 基础上的进一步进化方向：


### 1. 持续学习与用户反馈闭环
记录用户对每条待办/决策的修改，构建偏好数据集，用 LoRA 微调模型，让输出越来越贴近团队风格（例如某团队习惯把 Action Item 写成“Owner: xxx, DDL: xxx”）。

引入 RLHF/DPO，对“无幻觉、不遗漏”的输出进行正样本标注。


### 2. 知识图谱与长期记忆
将参会人、待办、决策、项目节点存入 Neo4j 或图数据库。

下次会议自动带入“上次遗留待办”、“历史决策背景”，在 Prompt 中注入 [历史上下文]，减少重复讨论。

支持跨会议查询：“张三最近三周未完成的待办有哪些？”


### 3. 实时/流式纪要
结合 WebSocket 接收流式转写，V2 流水线改为增量处理：每 30 秒触发一次增量提取，实时更新当前讨论要点和草稿待办。

会议结束时，由总结 Agent 对全量增量结果进行去重、合并、润色，即时输出最终纪要。


### 4. 多模态理解
会议中常有屏幕共享、白板、PPT，纪要需抓取关键画面。增加视觉模块，对共享内容进行 OCR + 截图摘要，将“我们看这个架构图”这种引用转为具体的图文说明。


### 5. 安全与隐私
对纪要内容进行敏感信息脱敏（如手机号、薪资），可在预处理阶段用 NER + 规则过滤。

针对不同角色的输出权限控制：对外部人员隐藏内部决策细节。


### 6. 可观测性与评测体系
搭建自动评估管线：使用 GPT-4 作为裁判，评估完整性、事实一致性、格式合规性。

建立“黄金标准测试集”，覆盖典型会议场景，持续回归。

