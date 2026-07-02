from app.config import ENABLE_LLM_SEMANTIC_VALIDATION, MAX_VALIDATION_RETRIES
from app.models.meeting_minutes import Decision, KeyPoint, MeetingMinutes, Participant, TodoList
from app.models.task import ProgressCallback
from app.agent import extractors
from app.agent.extractors import ExtractedFields
from app.agent.preprocess_transcript import PreprocessedTranscript
from app.agent_presets.output_profile import validate_output
from app.agent_presets.scene_configs import SceneConfig
from app.agent.validators.semantic_rules import validate_semantic_rules
from app.agent.validators.structural import validate_structure
from app.agent.validators.validation_issue import ValidationIssue
from app.agent.validators.semantic_llm import validate_semantic_llm
from app.services.llm_client import LLMClient


class PipelineValidationError(Exception):
    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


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
        issues = await _collect_issues(minutes, scene_config, transcript, llm)
        _apply_warnings(minutes, issues)
        errors = [issue for issue in issues if issue.severity == "error"]
        if not errors:
            break
        if attempt >= MAX_VALIDATION_RETRIES - 1:
            raise PipelineValidationError(
                "Schema 校验失败，重试后仍无法生成有效纪要",
                field=errors[0].field,
            )
        minutes = await _retry_failed_fields(
            errors=errors,
            minutes=minutes,
            preprocessed=preprocessed,
            scene_config=scene_config,
            industry=industry,
            llm=llm,
        )

    if on_progress:
        on_progress("stage", {"name": "validating", "progress": 100})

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
) -> list[ValidationIssue]:
    issues = collect_validation_issues(minutes, scene_config, transcript)
    has_errors = any(issue.severity == "error" for issue in issues)
    if ENABLE_LLM_SEMANTIC_VALIDATION and not has_errors:
        issues.extend(await validate_semantic_llm(minutes, transcript, llm))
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
) -> MeetingMinutes:
    fields_to_retry = {issue.field for issue in errors}
    frozen = ExtractedFields(
        participants=minutes.participants,
        key_points=minutes.key_points,
        todo_list=minutes.todo_list,
        decisions=minutes.decisions,
    )
    hints = [issue.format_hint() for issue in errors]
    extracted = await extractors.extract_fields(
        preprocessed,
        scene_config,
        industry,
        llm,
        fields_to_retry=fields_to_retry,
        frozen=frozen,
        correction_hints=hints,
    )
    return MeetingMinutes(
        type=minutes.type,
        started=minutes.started,
        time=minutes.time,
        title=minutes.title,
        scene_id=minutes.scene_id,
        industry=minutes.industry,
        participants=extracted.participants,
        key_points=extracted.key_points,
        todo_list=extracted.todo_list,
        decisions=extracted.decisions,
        extra_info=minutes.extra_info,
    )
