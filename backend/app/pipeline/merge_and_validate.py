from app.models.meeting_minutes import Decision, KeyPoint, MeetingMinutes, Participant, TodoList
from app.models.task import ProgressCallback
from app.pipeline import extractors
from app.pipeline.preprocess_transcript import PreprocessedTranscript
from app.profiles.scene_configs import SceneConfig, get_scene_config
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

    errors = _validate(minutes, scene_config, transcript)
    if errors:
        minutes = await _retry_failed(
            errors=errors,
            minutes=minutes,
            preprocessed=preprocessed,
            scene_config=scene_config,
            industry=industry,
            llm=llm,
            transcript=transcript,
        )

    if on_progress:
        on_progress("stage", {"name": "validating", "progress": 100})

    return minutes


def _infer_type(scene_id: str) -> str:
    return _SCENE_TYPE_LABELS.get(scene_id, "通用会议")


def _infer_title(scene_id: str) -> str:
    return _SCENE_TITLES.get(scene_id, "会议纪要")


def _validate(minutes: MeetingMinutes, scene_config: SceneConfig, transcript: str) -> list[str]:
    errors: list[str] = []
    profile = scene_config.output_profile

    if profile.require_decisions and not minutes.decisions:
        errors.append("decisions")
    if profile.min_todo_items and len(minutes.todo_list) < profile.min_todo_items:
        errors.append("todo_list")

    for block in (
        minutes.key_points,
        minutes.todo_list,
        minutes.decisions,
    ):
        for item in block:
            oc = getattr(item, "original_content", None)
            if oc and oc.lower() not in transcript.lower():
                errors.append(type(item).__name__)

    return list(set(errors))


async def _retry_failed(
    *,
    errors: list[str],
    minutes: MeetingMinutes,
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    transcript: str,
) -> MeetingMinutes:
    participants = minutes.participants
    key_points = minutes.key_points
    todo_list = minutes.todo_list
    decisions = minutes.decisions

    if "todo_list" in errors or "TodoList" in errors:
        todo_list = await extractors.extract_todo_list(
            preprocessed, scene_config, industry, llm, None, 80
        )
    if "decisions" in errors or "Decision" in errors:
        decisions = await extractors.extract_decisions(
            preprocessed, scene_config, industry, llm, None, 85
        )
    if "Participant" in errors:
        participants = await extractors.extract_participants(
            preprocessed, scene_config, industry, llm, None, 40
        )
    if "KeyPoint" in errors:
        key_points = await extractors.extract_key_points(
            preprocessed, scene_config, industry, llm, None, 55
        )

    retried = MeetingMinutes(
        type=minutes.type,
        started=minutes.started,
        time=minutes.time,
        title=minutes.title,
        scene_id=minutes.scene_id,
        industry=minutes.industry,
        participants=participants,
        key_points=key_points,
        todo_list=todo_list,
        decisions=decisions,
        extra_info=minutes.extra_info,
    )
    retry_errors = _validate(retried, scene_config, transcript)
    if retry_errors:
        raise PipelineValidationError(
            "Schema 校验失败，重试后仍无法生成有效纪要",
            field=retry_errors[0],
        )
    return retried
