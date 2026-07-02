import json
import logging

from app.config import ENABLE_LLM_SEMANTIC_VALIDATION
from app.models.meeting_minutes import MeetingMinutes
from app.agent.validators.validation_issue import ValidationIssue
from app.services.llm_client import LLMClient

logger = logging.getLogger(__name__)

_SEMANTIC_SYSTEM = """你是会议纪要质量审查员。输入为转写摘要与四块 JSON。
仅输出 JSON：{"issues":[{"field":"key_points|todo_list|decisions","index":0,"rule":"...","message":"..."}]}
检查：跨字段重复、待办实为决策、决策 status 与内容矛盾。无问题时返回 {"issues":[]}。"""


async def validate_semantic_llm(
    minutes: MeetingMinutes,
    transcript: str,
    llm: LLMClient,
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
        data = await llm.chat_json(_SEMANTIC_SYSTEM, user)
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
