import json
from dataclasses import dataclass

from pydantic import BaseModel

from app.models.meeting_minutes import Decision, KeyPoint, Participant, TodoList
from app.models.task import ProgressCallback
from app.agent.preprocess_transcript import PreprocessedTranscript
from app.agent_presets.prompts import get_scene_prompt
from app.agent_presets.scene_configs import SceneConfig
from app.agent_presets.software_dev import get_prompt_addon
from app.services.llm_client import LLMClient

JSON_INSTRUCTION = (
    "返回 JSON；KeyPoint、TodoList、Decision 须含 original_content 引用原文子串。"
)


@dataclass
class ExtractedFields:
    participants: list[Participant]
    key_points: list[KeyPoint]
    todo_list: list[TodoList]
    decisions: list[Decision]


def _dedupe_key(item: BaseModel) -> str:
    original = getattr(item, "original_content", None)
    if original:
        return original
    name = getattr(item, "name", None)
    if name:
        return name
    return item.model_dump_json()


def _build_system_prompt(scene_config: SceneConfig, industry: str) -> str:
    lines = [
        get_scene_prompt(scene_config.scene_id),
        get_prompt_addon(industry),
        "",
        "从会议转写中提取完整 JSON，包含 participants、key_points、todo_list、decisions 四个数组。",
        "",
        "字段边界：",
        "- key_points：讨论过程与要点，非最终定论",
        "- decisions：已达成的定论或明确提议，status 为 confirmed 或 proposed",
        "- todo_list：可执行行动项，含 owner、deadline",
        "- 禁止同一事实重复填入多个字段",
        "",
    ]

    lines.extend(
        [
            "JSON 结构：",
            "- participants[]: {name, role?, department?, confidence?}",
            "- key_points[]: {topic?, point, speaker?, original_content?}",
            "- todo_list[]: {task, owner?, deadline?, status?, original_content?}",
            "- decisions[]: {decision_content, proposer?, status, original_content?}",
            JSON_INSTRUCTION,
        ]
    )
    return "\n".join(lines)


def _parse_extract_response(data: dict) -> ExtractedFields:
    return ExtractedFields(
        participants=[Participant.model_validate(p) for p in data.get("participants", [])],
        key_points=[KeyPoint.model_validate(k) for k in data.get("key_points", [])],
        todo_list=[TodoList.model_validate(t) for t in data.get("todo_list", [])],
        decisions=[Decision.model_validate(d) for d in data.get("decisions", [])],
    )


def _emit_partial_events(
    fields: ExtractedFields,
    on_progress: ProgressCallback | None,
) -> None:
    if not on_progress:
        return
    on_progress(
        "partial_participants",
        {"participants": [p.model_dump() for p in fields.participants]},
    )
    on_progress(
        "partial_key_points",
        {"key_points": [k.model_dump() for k in fields.key_points]},
    )
    on_progress(
        "partial_todo_list",
        {"todo_list": [t.model_dump() for t in fields.todo_list]},
    )
    on_progress(
        "partial_decisions",
        {"decisions": [d.model_dump() for d in fields.decisions]},
    )


def _merge_extracted_fields(results: list[ExtractedFields]) -> ExtractedFields:
    participants = _dedupe_items([p for r in results for p in r.participants])
    key_points = _dedupe_items([k for r in results for k in r.key_points])
    todo_list = _dedupe_items([t for r in results for t in r.todo_list])
    decisions = _dedupe_items([d for r in results for d in r.decisions])
    return ExtractedFields(
        participants=participants,
        key_points=key_points,
        todo_list=todo_list,
        decisions=decisions,
    )


def _dedupe_items(items: list[BaseModel]) -> list:
    seen: set[str] = set()
    merged = []
    for item in items:
        key = _dedupe_key(item)
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
    return merged


async def _extract_from_llm(
    chunk: str,
    system: str,
    llm: LLMClient,
) -> ExtractedFields:
    data = await llm.chat_json(system, chunk)
    return _parse_extract_response(data)


def _serialize_candidates(candidates: ExtractedFields) -> str:
    return json.dumps(
        {
            "participants": [p.model_dump() for p in candidates.participants],
            "key_points": [k.model_dump() for k in candidates.key_points],
            "todo_list": [t.model_dump() for t in candidates.todo_list],
            "decisions": [d.model_dump() for d in candidates.decisions],
        },
        ensure_ascii=False,
    )


async def _extract_final(
    transcript: str,
    candidates: ExtractedFields,
    system: str,
    llm: LLMClient,
) -> ExtractedFields:
    user = (
        f"完整转写：\n{transcript}\n\n"
        f"初步提取候选（可能重复或矛盾，请对齐 owner/participants、去重并产出最终 JSON）：\n"
        f"{_serialize_candidates(candidates)}"
    )
    data = await llm.chat_json(system, user)
    return _parse_extract_response(data)


async def extract_meeting_minutes(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None,
    progress: int,
    *,
    retry_context: str | None = None,
) -> ExtractedFields:
    system = _build_system_prompt(scene_config, industry)
    if retry_context:
        system += f"\n\n重试说明：\n{retry_context}"

    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})

    chunks = [c for c in preprocessed.chunks if c.strip()]
    if len(chunks) <= 1:
        data = await llm.chat_json(system, preprocessed.text)
        fields = _parse_extract_response(data)
        _emit_partial_events(fields, on_progress)
        return fields

    map_results: list[ExtractedFields] = []
    accumulated = ExtractedFields([], [], [], [])

    for chunk in chunks:
        chunk_fields = await _extract_from_llm(chunk, system, llm)
        map_results.append(chunk_fields)
        accumulated = _merge_extracted_fields([accumulated, chunk_fields])
        _emit_partial_events(accumulated, on_progress)

    candidates = _merge_extracted_fields(map_results)
    fields = await _extract_final(preprocessed.text, candidates, system, llm)
    _emit_partial_events(fields, on_progress)
    return fields


def _build_field_retry_prompt(
    scene_config: SceneConfig,
    industry: str,
    fields_to_retry: set[str],
    frozen: ExtractedFields,
    correction_hints: list[str],
) -> str:
    frozen_labels = [
        field
        for field in ("participants", "key_points", "todo_list", "decisions")
        if field not in fields_to_retry
    ]
    lines = [
        _build_system_prompt(scene_config, industry),
        "",
        "定向重提取：",
        f"- 仅重生成：{', '.join(sorted(fields_to_retry))}",
        f"- 已确认勿改动：{', '.join(frozen_labels) or '无'}",
        "",
        "修正指令：",
        *[f"- {hint}" for hint in correction_hints],
        "",
        "已确认字段（上下文，勿改动）：",
        _serialize_candidates(frozen),
        JSON_INSTRUCTION,
    ]
    return "\n".join(lines)


def _merge_retried_fields(
    frozen: ExtractedFields,
    retried: ExtractedFields,
    fields_to_retry: set[str],
) -> ExtractedFields:
    return ExtractedFields(
        participants=retried.participants
        if "participants" in fields_to_retry
        else frozen.participants,
        key_points=retried.key_points if "key_points" in fields_to_retry else frozen.key_points,
        todo_list=retried.todo_list if "todo_list" in fields_to_retry else frozen.todo_list,
        decisions=retried.decisions if "decisions" in fields_to_retry else frozen.decisions,
    )


async def extract_fields(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    *,
    fields_to_retry: set[str],
    frozen: ExtractedFields,
    correction_hints: list[str],
    on_progress: ProgressCallback | None = None,
    progress: int = 85,
) -> ExtractedFields:
    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})

    system = _build_field_retry_prompt(
        scene_config, industry, fields_to_retry, frozen, correction_hints
    )
    chunks = [chunk for chunk in preprocessed.chunks if chunk.strip()]
    if len(chunks) <= 1:
        data = await llm.chat_json(system, preprocessed.text)
        parsed = _parse_extract_response(data)
    else:
        parsed = await _extract_final(preprocessed.text, frozen, system, llm)

    return _merge_retried_fields(frozen, parsed, fields_to_retry)
