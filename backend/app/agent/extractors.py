import asyncio
import json
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel

from app.models.meeting_minutes import Decision, KeyPoint, Participant, TodoList
from app.models.task import ProgressCallback
from app.services.logger import log_agent_node
from app.agent.normalize_deadline import normalize_todo_deadlines
from app.agent.preprocess_transcript import PreprocessedTranscript
from app.agent_presets.prompts import (
    get_deadline_rules,
    get_field_isolation,
    get_reduce_dedup,
    get_scene_prompt,
)
from app.agent_presets.scene_configs import SceneConfig
from app.agent_presets.industry_terms import get_prompt_addon
from app.services.llm_client import LLMClient, build_llm_delta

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


def _build_system_prompt(
    scene_config: SceneConfig,
    industry: str,
    reference_date: date | None = None,
) -> str:
    anchor = reference_date or date.today()
    lines = [
        get_scene_prompt(scene_config.scene_id),
        get_prompt_addon(industry),
        "",
        get_field_isolation(),
        "",
        get_deadline_rules(anchor.isoformat()),
        "",
        "从会议转写中提取完整 JSON，包含 participants、key_points、todo_list、decisions 四个数组。",
        "",
        "提取后自检：同一 original_content 不得跨字段重复；decisions 条目不得含负责人/截止时间/动词任务。",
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


def _parse_extract_response(
    data: dict,
    reference_date: date | None = None,
) -> ExtractedFields:
    anchor = reference_date or date.today()
    todo_list = [
        TodoList.model_validate(t) for t in data.get("todo_list", [])
    ]
    todo_list = normalize_todo_deadlines(todo_list, anchor)
    return ExtractedFields(
        participants=[Participant.model_validate(p) for p in data.get("participants", [])],
        key_points=[KeyPoint.model_validate(k) for k in data.get("key_points", [])],
        todo_list=todo_list,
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
    # ponytail: dedupe by original_content/name only; catches same-chunk LLM dupes and
    # verbatim repeats, not cross-chunk semantic dupes — those go to Reduce prompt.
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
    reference_date: date,
    on_progress: ProgressCallback | None = None,
    *,
    label: str = "extract",
) -> ExtractedFields:
    data = await llm.chat_json(
        system,
        chunk,
        on_delta=build_llm_delta(on_progress, label),
        label=label,
    )
    return _parse_extract_response(data, reference_date)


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
    reference_date: date,
    on_progress: ProgressCallback | None = None,
    *,
    label: str = "extract_final",
) -> ExtractedFields:
    user = (
        f"基准日期（「今天」= {reference_date.isoformat()}）\n\n"
        f"完整转写：\n{transcript}\n\n"
        f"初步提取候选（可能重复或矛盾，请对齐 owner/participants、去重并产出最终 JSON）：\n\n"
        f"{get_reduce_dedup()}\n\n"
        f"{_serialize_candidates(candidates)}"
    )
    data = await llm.chat_json(
        system,
        user,
        on_delta=build_llm_delta(on_progress, label),
        label=label,
    )
    return _parse_extract_response(data, reference_date)


def _log_extracted_counts(function: str, node: str, fields: ExtractedFields) -> None:
    log_agent_node(
        function,
        node,
        {
            "participants": len(fields.participants),
            "key_points": len(fields.key_points),
            "todo_list": len(fields.todo_list),
            "decisions": len(fields.decisions),
        },
    )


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

    reference_date = date.today()

    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})

    chunks = [c for c in preprocessed.chunks if c.strip()]
    log_agent_node(
        "extract_meeting_minutes",
        "start",
        {
            "scene_id": scene_config.scene_id,
            "chunks": len(chunks),
            "has_retry_context": bool(retry_context),
        },
    )

    if len(chunks) <= 1:
        fields = await _extract_from_llm(
            preprocessed.text,
            system,
            llm,
            reference_date,
            on_progress,
            label="extract",
        )
        _emit_partial_events(fields, on_progress)
        _log_extracted_counts("extract_meeting_minutes", "single_pass_complete", fields)
        return fields

    async def extract_chunk(index: int, chunk: str) -> tuple[int, ExtractedFields]:
        chunk_fields = await _extract_from_llm(
            chunk,
            system,
            llm,
            reference_date,
            on_progress,
            label=f"extract_chunk_{index}",
        )
        return index, chunk_fields

    gathered = await asyncio.gather(
        *(extract_chunk(index, chunk) for index, chunk in enumerate(chunks, start=1))
    )
    map_results = [
        chunk_fields
        for _, chunk_fields in sorted(gathered, key=lambda item: item[0])
    ]
    for index, chunk_fields in enumerate(map_results, start=1):
        log_agent_node(
            "extract_meeting_minutes",
            "map_chunk",
            {
                "chunk_index": index,
                "chunk_total": len(chunks),
                "participants": len(chunk_fields.participants),
                "key_points": len(chunk_fields.key_points),
                "todo_list": len(chunk_fields.todo_list),
                "decisions": len(chunk_fields.decisions),
            },
        )

    accumulated = ExtractedFields([], [], [], [])
    for chunk_fields in map_results:
        accumulated = _merge_extracted_fields([accumulated, chunk_fields])
        _emit_partial_events(accumulated, on_progress)

    candidates = accumulated
    log_agent_node(
        "extract_meeting_minutes",
        "reduce_start",
        {
            "candidates_participants": len(candidates.participants),
            "candidates_key_points": len(candidates.key_points),
            "candidates_todo_list": len(candidates.todo_list),
            "candidates_decisions": len(candidates.decisions),
        },
    )
    fields = await _extract_final(
        preprocessed.text, candidates, system, llm, reference_date, on_progress
    )
    _emit_partial_events(fields, on_progress)
    _log_extracted_counts("extract_meeting_minutes", "complete", fields)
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

    log_agent_node(
        "extract_fields",
        "start",
        {
            "fields_to_retry": sorted(fields_to_retry),
            "hints": correction_hints,
            "chunks": len([chunk for chunk in preprocessed.chunks if chunk.strip()]),
        },
    )

    system = _build_field_retry_prompt(
        scene_config, industry, fields_to_retry, frozen, correction_hints
    )
    reference_date = date.today()
    chunks = [chunk for chunk in preprocessed.chunks if chunk.strip()]
    if len(chunks) <= 1:
        parsed = await _extract_from_llm(
            preprocessed.text,
            system,
            llm,
            reference_date,
            on_progress,
            label="extract_retry",
        )
    else:
        parsed = await _extract_final(
            preprocessed.text,
            frozen,
            system,
            llm,
            reference_date,
            on_progress,
            label="extract_retry",
        )

    merged = _merge_retried_fields(frozen, parsed, fields_to_retry)
    _emit_partial_events(merged, on_progress)
    _log_extracted_counts("extract_fields", "complete", merged)
    return merged
