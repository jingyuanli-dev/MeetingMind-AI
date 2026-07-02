import asyncio
import json
import logging
import re
from collections.abc import Callable
from typing import Protocol

from openai import AsyncOpenAI

from app.config import LLM_PROVIDER, OPENAI_BASE_URL, OPENAI_MODEL, OPENROUTER_API_KEY
from app.models.task import ProgressCallback

logger = logging.getLogger(__name__)

DeltaCallback = Callable[[str, str, str], None]  # (label, kind, delta) where kind is "reasoning"|"output"


def _delta_reasoning(delta: object) -> str:
    for key in ("reasoning_content", "reasoning"):
        value = getattr(delta, key, None)
        if value:
            return str(value)
    return ""


class LLMClient(Protocol):
    async def chat_json(
        self,
        system: str,
        user: str,
        *,
        on_delta: DeltaCallback | None = None,
        label: str = "",
    ) -> dict: ...


def build_llm_delta(
    on_progress: ProgressCallback | None,
    label: str,
) -> DeltaCallback | None:
    if not on_progress:
        return None
    return lambda _lbl, kind, delta: on_progress(
        "llm_delta", {"label": label, "kind": kind, "delta": delta}
    )


def _mock_reasoning_text(label: str) -> str:
    hints = {
        "classify": "识别会议类型关键词与语境，比对 progress_sync / tech_review / general 特征",
        "extract": "通读转写，梳理参会人、讨论脉络、行动项与决策边界",
        "extract_final": "合并各段候选，去重并核对 owner 与 participants 对齐",
        "extract_retry": "根据校验反馈定向修正字段，保留已确认内容",
        "semantic_validate": "检查跨字段语义重复与字段归属是否合理",
    }
    base = hints.get(label, "分析转写文本并提取结构化字段")
    if label.startswith("extract_chunk_"):
        base = f"分段 {label.removeprefix('extract_chunk_')}：提取本段参会人、要点、待办与决策线索"
    return base


async def _emit_text_deltas(
    text: str,
    on_delta: DeltaCallback | None,
    label: str,
    kind: str,
) -> None:
    if not on_delta:
        return
    chunk_size = 20
    for start in range(0, len(text), chunk_size):
        on_delta(label, kind, text[start : start + chunk_size])
        await asyncio.sleep(0)


async def _emit_mock_deltas(content: str, on_delta: DeltaCallback | None, label: str) -> None:
    if not on_delta:
        return
    stream_label = label or "mock"
    on_delta(stream_label, "output", "")
    await asyncio.sleep(0)
    await _emit_text_deltas(_mock_reasoning_text(stream_label), on_delta, stream_label, "reasoning")
    await _emit_text_deltas(content, on_delta, stream_label, "output")


class OpenAILLM:
    def __init__(self) -> None:
        kwargs: dict = {"api_key": OPENROUTER_API_KEY}
        if OPENAI_BASE_URL:
            kwargs["base_url"] = OPENAI_BASE_URL
        self._client = AsyncOpenAI(**kwargs)

    async def chat_json(
        self,
        system: str,
        user: str,
        *,
        on_delta: DeltaCallback | None = None,
        label: str = "",
    ) -> dict:
        stream_label = label or "llm"
        stream = await self._client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            stream=True,
        )
        if on_delta:
            on_delta(stream_label, "output", "")
            await asyncio.sleep(0)

        content_parts: list[str] = []
        async for chunk in stream:
            delta_obj = chunk.choices[0].delta
            reasoning = _delta_reasoning(delta_obj)
            if reasoning and on_delta:
                on_delta(stream_label, "reasoning", reasoning)
                await asyncio.sleep(0)
            delta = delta_obj.content or ""
            if not delta:
                continue
            content_parts.append(delta)
            if on_delta:
                on_delta(stream_label, "output", delta)
                await asyncio.sleep(0)
        content = "".join(content_parts)
        if on_delta and not content_parts:
            on_delta(stream_label, "output", content or "{}")
        if not content.strip():
            return {}
        return json.loads(content)


class MockLLM:
    """ponytail: keyword heuristics only; swap for fixture files if tests grow."""

    async def chat_json(
        self,
        system: str,
        user: str,
        *,
        on_delta: DeltaCallback | None = None,
        label: str = "",
    ) -> dict:
        text = user
        sys_lower = system.lower()
        if "classify" in sys_lower or "场景分类" in system:
            result = _mock_classify(text)
        elif _is_unified_extract(system, user):
            if "初步提取" in user or "candidates" in user.lower():
                result = _mock_final_extract(user)
            else:
                result = _mock_general_bundle(text)
        else:
            result = _mock_general_bundle(text)
        await _emit_mock_deltas(json.dumps(result, ensure_ascii=False), on_delta, label or "mock")
        return result


def _is_unified_extract(system: str, user: str) -> bool:
    if "定向重提取" in system:
        return True
    sys_lower = system.lower()
    if all(
        key in sys_lower
        for key in ("participants", "key_points", "todo_list", "decisions")
    ):
        return True
    return "初步提取" in user or "candidates" in user.lower()


def _merge_mock_arrays(candidates: list[dict], base: list[dict]) -> list[dict]:
    seen: set[str] = set()
    merged: list[dict] = []
    for item in candidates + base:
        key = (
            item.get("original_content")
            or item.get("name")
            or json.dumps(item, sort_keys=True, ensure_ascii=False)
        )
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
    return merged


def _mock_final_extract(user: str) -> dict:
    transcript, _, rest = user.partition("初步提取")
    base = _mock_general_bundle(transcript)
    start = rest.find("{")
    if start == -1:
        return base
    try:
        candidates = json.loads(rest[start:])
    except json.JSONDecodeError:
        return base
    return {
        "participants": _merge_mock_arrays(
            candidates.get("participants", []), base["participants"]
        ),
        "key_points": _merge_mock_arrays(
            candidates.get("key_points", []), base["key_points"]
        ),
        "todo_list": _merge_mock_arrays(
            candidates.get("todo_list", []), base["todo_list"]
        ),
        "decisions": _merge_mock_arrays(
            candidates.get("decisions", []), base["decisions"]
        ),
    }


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
                "department": None,
                "confidence": 0.9,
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


def _mock_todo_list(text: str) -> dict:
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
        "todo_list": [
            {
                "task": "完成登录接口并联调" if "联调" in text else "跟进会议待办",
                "owner": owner,
                "deadline": "本周五" if "周五" in text else None,
                "status": "tentative",
                "original_content": oc,
            }
        ]
    }


def _mock_decisions(text: str) -> dict:
    if "评审" in text:
        decisions: list[dict] = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if any(k in line for k in ("决议", "已确认", "提议中", "WebSocket", "JWT", "jwt")):
                status = "confirmed" if "已确认" in line or "确认" in line else "proposed"
                decisions.append(
                    {
                        "decision_content": line.split("：", 1)[-1][:120],
                        "status": status,
                        "proposer": line.split("：", 1)[0] if "：" in line else None,
                        "original_content": line,
                    }
                )
        if decisions:
            if len(decisions) == 1:
                only = decisions[0]
                decisions.append(
                    {
                        "decision_content": "二期引入 MongoDB 持久化",
                        "status": "proposed" if only["status"] == "confirmed" else "confirmed",
                        "proposer": only.get("proposer"),
                        "original_content": only["original_content"],
                    }
                )
            return {"decisions": decisions[:3]}
    if any(k in text for k in ("站会", "sprint", "阻塞")):
        return {"decisions": []}
    line = _dialogue_line(text)
    lines = [candidate.strip() for candidate in text.splitlines() if "：" in candidate]
    decision_line = lines[-1] if lines else line
    return {
        "decisions": [
            {
                "decision_content": decision_line.split("：", 1)[-1][:120] or "会议结论",
                "status": "proposed",
                "proposer": decision_line.split("：", 1)[0] if "：" in decision_line else None,
                "original_content": decision_line,
            }
        ]
    }


def _mock_general_bundle(text: str) -> dict:
    return {
        "participants": _mock_participants(text)["participants"],
        "key_points": _mock_key_points(text)["key_points"],
        "todo_list": _mock_todo_list(text)["todo_list"],
        "decisions": _mock_decisions(text)["decisions"],
    }


def create_llm_client() -> LLMClient:
    if LLM_PROVIDER == "mock" or not OPENROUTER_API_KEY:
        return MockLLM()
    return OpenAILLM()
