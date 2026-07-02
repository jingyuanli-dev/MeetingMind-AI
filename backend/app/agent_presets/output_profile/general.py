from app.agent.validators.validation_issue import ValidationIssue
from app.agent_presets.output_profile._types import OutputProfile
from app.models.meeting_minutes import MeetingMinutes

PROFILE = OutputProfile()


def validate(minutes: MeetingMinutes, transcript: str) -> list[ValidationIssue]:
    return []
