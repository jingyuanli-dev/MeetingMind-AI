import json
import logging
import re
from typing import Protocol

from openai import AsyncOpenAI

from app.config import ASR_PROVIDER, LLM_MODEL, OPENAI_API_KEY

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    async def chat_json(self, system: str, user: str) -> dict: ...


class OpenAILLM:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=OPENAI_API_KEY)

    async def chat_json(self, system: str, user: str) -> dict:
        resp = await self._client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)


class MockLLM:
    """ponytail: keyword heuristics only; swap for fixture files if tests grow."""

    async def chat_json(self, system: str, user: str) -> dict:
        text = user
        sys_lower = system.lower()
        if "classify" in sys_lower or "场景分类" in system:
            return _mock_classify(text)
        if "participants[]" in sys_lower or "参会人" in system:
            return _mock_participants(text)
        if "decisions[]" in sys_lower:
            return _mock_decisions(text)
        if "action_items[]" in sys_lower:
            return _mock_action_items(text)
        if "key_points[]" in sys_lower:
            return _mock_key_points(text)
        return _mock_general_bundle(text)


def _first_line(text: str, prefix: str) -> str:
    for line in text.splitlines():
        if line.strip().startswith(prefix):
            return line.strip()
    return prefix


def _mock_classify(text: str) -> dict:
    if any(k in text for k in ("站会", "阻塞", "sprint", "进度")):
        return {"scene_id": "progress_sync", "confidence": 0.92}
    if any(k in text for k in ("评审", "架构", "方案", "技术选型")):
        return {"scene_id": "tech_review", "confidence": 0.88}
    return {"scene_id": "general", "confidence": 0.55}


def _mock_participants(text: str) -> dict:
    seen: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^([^：:]+)[：:]", line.strip())
        if m:
            name = m.group(1).strip()
            if name and name not in seen:
                seen.append(name)
    if not seen:
        seen = ["参会人"]
    return {
        "participants": [
            {
                "name": name,
                "role": None,
                "confidence": 0.9,
                "original_content": _first_line(text, name),
            }
            for name in seen[:5]
        ]
    }


def _dialogue_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line and "：" in line and not line.startswith("【"):
            return line
    return text.strip()[:120]


def _mock_key_points(text: str) -> dict:
    line = _dialogue_line(text)
    speaker, _, body = line.partition("：")
    return {
        "key_points": [
            {
                "topic": "讨论要点",
                "point": body[:120] or "会议讨论",
                "speaker": speaker.strip() or None,
                "original_content": line,
            }
        ]
    }


def _mock_action_items(text: str) -> dict:
    line = ""
    for candidate in text.splitlines():
        candidate = candidate.strip()
        if "负责" in candidate or "联调" in candidate or "完成" in candidate:
            line = candidate
            break
    oc = line or text.splitlines()[0].strip()
    owner = None
    m = re.match(r"^([^（：:]+)", oc)
    if m:
        owner = m.group(1).strip()
    return {
        "action_items": [
            {
                "description": "完成登录接口并联调" if "联调" in text else "跟进会议待办",
                "owner": owner,
                "due_date": "本周五" if "周五" in text else None,
                "status": "tentative",
                "original_content": oc,
            }
        ]
    }


def _mock_decisions(text: str) -> dict:
    if "评审" in text:
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if any(k in line for k in ("决议", "已确认", "提议中", "WebSocket", "JWT", "jwt")):
                status = "confirmed" if "已确认" in line or "确认" in line else "proposed"
                return {
                    "decisions": [
                        {
                            "decision": line.split("：", 1)[-1][:120],
                            "status": status,
                            "proposer": line.split("：", 1)[0] if "：" in line else None,
                            "original_content": line,
                        }
                    ]
                }
    if any(k in text for k in ("站会", "sprint", "阻塞")):
        return {"decisions": []}
    line = _dialogue_line(text)
    return {
        "decisions": [
            {
                "decision": line.split("：", 1)[-1][:120] or "会议结论",
                "status": "proposed",
                "proposer": line.split("：", 1)[0] if "：" in line else None,
                "original_content": line,
            }
        ]
    }


def _mock_general_bundle(text: str) -> dict:
    return {
        "participants": _mock_participants(text)["participants"],
        "key_points": _mock_key_points(text)["key_points"],
        "action_items": _mock_action_items(text)["action_items"],
        "decisions": _mock_decisions(text)["decisions"],
    }


def create_llm_client() -> LLMClient:
    if ASR_PROVIDER == "mock" or not OPENAI_API_KEY:
        return MockLLM()
    return OpenAILLM()
