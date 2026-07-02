import json
import logging

from app.config import ENABLE_LLM_SEMANTIC_VALIDATION
from app.models.meeting_minutes import MeetingMinutes
from app.models.task import ProgressCallback
from app.agent.validators.validation_issue import ValidationIssue
from app.services.llm_client import LLMClient, build_llm_delta

logger = logging.getLogger(__name__)

_SEMANTIC_SYSTEM = """你是会议纪要质量审查员。输入为转写摘要与四块 JSON。
仅输出 JSON：{"issues":[{"field":"key_points|todo_list|decisions","index":0,"rule":"...","message":"..."}]}

三层隔离规则：
- key_points：过程（观点/分歧/现状），禁止定论与任务
- decisions：静态最终结果（口径/排期/定案），禁止负责人/截止时间/动词任务
- todo_list：落地动作（负责人+截止时间），禁止规则/定论/过程

检查项：
- 跨字段重复（同一事实落入多层）
- 待办句式误入 decisions（含负责人/截止时间/完成/修复/跟进）
- 讨论观点 duplicate decisions（过程性内容不应进 decisions）
- 排期/口径定论误入 todo_list（静态定论应在 decisions）
- 决策 status 与内容矛盾

无问题时返回 {"issues":[]}。"""


async def validate_semantic_llm(
    minutes: MeetingMinutes,
    transcript: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> list[ValidationIssue]:
    if not ENABLE_LLM_SEMANTIC_VALIDATION:
        return []

    summary = transcript[:4000] if len(transcript) > 4000 else transcript
    payload = {
        "participants": [participant.model_dump() for participant in minutes.participants],
        "key_points": [item.model_dump() for item in minutes.key_points],
        "todo_list": [item.model_dump() for item in minutes.todo_list],
        "decisions": [item.model_dump() for item in minutes.decisions],
    }
    user = f"转写摘要：\n{summary}\n\n纪要 JSON：\n{json.dumps(payload, ensure_ascii=False)}"
    try:
        data = await llm.chat_json(
            _SEMANTIC_SYSTEM,
            user,
            on_delta=build_llm_delta(on_progress, "semantic_validate"),
            label="semantic_validate",
        )
    except Exception:
        logger.exception("LLM semantic validation failed; skipping")
        return []

    issues: list[ValidationIssue] = []
    for raw in data.get("issues", []):
        field = raw.get("field")
        if field not in ("key_points", "todo_list", "decisions"):
            continue
        index = raw.get("index")
        issues.append(
            ValidationIssue(
                field=field,
                rule=raw.get("rule", "semantic_llm"),
                message=raw.get("message", "LLM 语义校验发现问题"),
                index=index if isinstance(index, int) else None,
                severity="error",
            )
        )
    return issues
