from datetime import date

from app.config import ENABLE_LLM_SEMANTIC_VALIDATION, MAX_VALIDATION_RETRIES
from app.models.meeting_minutes import Decision, KeyPoint, MeetingMinutes, Participant, TodoList
from app.models.task import ProgressCallback
from app.agent.agent_log import log_agent_node
from app.agent import extractors
from app.agent.extractors import ExtractedFields
from app.agent.normalize_deadline import normalize_todo_deadlines
from app.agent.preprocess_transcript import PreprocessedTranscript
from app.agent_presets.output_profile import validate_output
from app.agent_presets.scene_configs import SceneConfig
from app.agent.validators.semantic_rules import validate_semantic_rules
from app.agent.validators.structural import validate_structure
from app.agent.validators.validation_issue import ValidationIssue
from app.agent.validators.semantic_llm import validate_semantic_llm
from app.services.llm_client import LLMClient


class PipelineValidationError(Exception):
    def __init__(
        self,
        message: str,
        field: str | None = None,
        issues: list[ValidationIssue] | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.field = field
        self.issues = issues or []
        self.details = details or {}


def _serialize_issue(issue: ValidationIssue) -> dict:
    return {
        "field": issue.field,
        "rule": issue.rule,
        "message": issue.message,
        "index": issue.index,
    }


def _build_minutes_snapshot(minutes: MeetingMinutes) -> dict:
    return {
        "participants": [participant.model_dump() for participant in minutes.participants],
        "key_points": [item.model_dump() for item in minutes.key_points],
        "todo_list": [item.model_dump() for item in minutes.todo_list],
        "decisions": [item.model_dump() for item in minutes.decisions],
    }


def _build_validation_error_details(
    errors: list[ValidationIssue],
    minutes: MeetingMinutes,
) -> dict:
    failed_issues = [_serialize_issue(issue) for issue in errors]
    error_fields = sorted({issue.field for issue in errors})
    details: dict = {
        "failed_issues": failed_issues,
        "error_fields": error_fields,
    }
    if "unknown" in error_fields or len(error_fields) == 1:
        details["minutes_snapshot"] = _build_minutes_snapshot(minutes)
    return details


_SCENE_TYPE_LABELS = {
    "progress_sync": "项目进度例会",
    "tech_review": "技术评审会",
    "general": "通用会议",
}

_SCENE_TITLES = {
    "progress_sync": "项目进度站会",
    "tech_review": "技术评审会",
    "general": "会议纪要",
}


async def merge_and_validate(
    *,
    scene_id: str,
    industry: str,
    participants: list[Participant],
    key_points: list[KeyPoint],
    todo_list: list[TodoList],
    decisions: list[Decision],
    transcript: str,
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> MeetingMinutes:
    if on_progress:
        on_progress("stage", {"name": "validating", "progress": 90})

    log_agent_node(
        "merge_and_validate",
        "start",
        {
            "scene_id": scene_id,
            "participants": len(participants),
            "key_points": len(key_points),
            "todo_list": len(todo_list),
            "decisions": len(decisions),
        },
    )

    todo_list = normalize_todo_deadlines(todo_list, date.today())

    minutes = MeetingMinutes(
        type=_infer_type(scene_id),
        title=_infer_title(scene_id),
        scene_id=scene_id,
        industry=industry,
        participants=participants,
        key_points=key_points,
        todo_list=todo_list,
        decisions=decisions,
        extra_info={},
    )

    for attempt in range(MAX_VALIDATION_RETRIES):
        issues = await _collect_issues(minutes, scene_config, transcript, llm, on_progress)
        _apply_warnings(minutes, issues)
        errors = [issue for issue in issues if issue.severity == "error"]
        warnings = [issue for issue in issues if issue.severity == "warning"]
        log_agent_node(
            "merge_and_validate",
            "validation_attempt",
            {
                "attempt": attempt + 1,
                "errors": len(errors),
                "warnings": len(warnings),
                "error_fields": sorted({issue.field for issue in errors}),
            },
        )
        if not errors:
            break
        if attempt >= MAX_VALIDATION_RETRIES - 1:
            details = _build_validation_error_details(errors, minutes)
            log_agent_node(
                "merge_and_validate",
                "failed",
                {
                    "attempt": attempt + 1,
                    "field": errors[0].field,
                    "message": errors[0].message,
                    **details,
                },
            )
            raise PipelineValidationError(
                "Schema 校验失败，重试后仍无法生成有效纪要",
                field=errors[0].field,
                issues=errors,
                details=details,
            )
        minutes = await _retry_failed_fields(
            errors=errors,
            minutes=minutes,
            preprocessed=preprocessed,
            scene_config=scene_config,
            industry=industry,
            llm=llm,
            on_progress=on_progress,
        )

    if on_progress:
        on_progress("stage", {"name": "validating", "progress": 100})

    log_agent_node(
        "merge_and_validate",
        "complete",
        {
            "scene_id": minutes.scene_id,
            "participants": len(minutes.participants),
            "key_points": len(minutes.key_points),
            "todo_list": len(minutes.todo_list),
            "decisions": len(minutes.decisions),
            "validation_warnings": len(minutes.extra_info.get("validation_warnings", [])),
        },
    )

    return minutes


def collect_validation_issues(
    minutes: MeetingMinutes,
    scene_config: SceneConfig,
    transcript: str,
) -> list[ValidationIssue]:
    issues = validate_structure(minutes, transcript)
    issues.extend(validate_output(minutes, scene_config.scene_id, transcript))
    issues.extend(validate_semantic_rules(minutes))
    return issues


async def _collect_issues(
    minutes: MeetingMinutes,
    scene_config: SceneConfig,
    transcript: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> list[ValidationIssue]:
    issues = collect_validation_issues(minutes, scene_config, transcript)
    has_errors = any(issue.severity == "error" for issue in issues)
    if ENABLE_LLM_SEMANTIC_VALIDATION and not has_errors:
        issues.extend(
            await validate_semantic_llm(minutes, transcript, llm, on_progress=on_progress)
        )
    return issues


def _apply_warnings(minutes: MeetingMinutes, issues: list[ValidationIssue]) -> None:
    warnings = [issue.message for issue in issues if issue.severity == "warning"]
    if warnings:
        minutes.extra_info["validation_warnings"] = warnings


def _infer_type(scene_id: str) -> str:
    return _SCENE_TYPE_LABELS.get(scene_id, "通用会议")


def _infer_title(scene_id: str) -> str:
    return _SCENE_TITLES.get(scene_id, "会议纪要")


async def _retry_failed_fields(
    *,
    errors: list[ValidationIssue],
    minutes: MeetingMinutes,
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> MeetingMinutes:
    fields_to_retry = {
        issue.field
        for issue in errors
        if issue.field in ("participants", "key_points", "todo_list", "decisions")
    }
    frozen = ExtractedFields(
        participants=minutes.participants,
        key_points=minutes.key_points,
        todo_list=minutes.todo_list,
        decisions=minutes.decisions,
    )
    hints = [issue.format_hint() for issue in errors]
    log_agent_node(
        "merge_and_validate",
        "retry_fields",
        {
            "fields": sorted(fields_to_retry),
            "hints": hints,
        },
    )
    extracted = await extractors.extract_fields(
        preprocessed,
        scene_config,
        industry,
        llm,
        fields_to_retry=fields_to_retry,
        frozen=frozen,
        correction_hints=hints,
        on_progress=on_progress,
    )
    return MeetingMinutes(
        type=minutes.type,
        started=minutes.started,
        title=minutes.title,
        scene_id=minutes.scene_id,
        industry=minutes.industry,
        participants=extracted.participants,
        key_points=extracted.key_points,
        todo_list=extracted.todo_list,
        decisions=extracted.decisions,
        extra_info=minutes.extra_info,
    )
