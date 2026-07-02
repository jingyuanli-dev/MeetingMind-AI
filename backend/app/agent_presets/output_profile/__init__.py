from app.agent.validators.validation_issue import ValidationIssue
from app.agent_presets.output_profile import general, progress_sync, tech_review
from app.agent_presets.output_profile._types import OutputProfile
from app.models.meeting_minutes import MeetingMinutes

SCENE_IDS: dict[str, tuple[OutputProfile, object]] = {
    "general": (general.PROFILE, general.validate),
    "tech_review": (tech_review.PROFILE, tech_review.validate),
    "progress_sync": (progress_sync.PROFILE, progress_sync.validate),
}


def get_output_profile(scene_id: str) -> OutputProfile:
    profile, _ = SCENE_IDS.get(scene_id, SCENE_IDS["general"])
    return profile


def validate_output(
    minutes: MeetingMinutes,
    scene_id: str,
    transcript: str,
) -> list[ValidationIssue]:
    _, validate_fn = SCENE_IDS.get(scene_id, SCENE_IDS["general"])
    return validate_fn(minutes, transcript)
