from app.agent.validators.validation_issue import ValidationIssue
from app.agent_presets.output_profile._types import OutputProfile
from app.models.meeting_minutes import MeetingMinutes

PROFILE = OutputProfile(
    emphasize_blockers=True,
    min_todo_items=1,
)


def validate(minutes: MeetingMinutes, transcript: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if len(minutes.todo_list) < PROFILE.min_todo_items:
        issues.append(
            ValidationIssue(
                field="todo_list",
                rule="min_items",
                message=(
                    f"todo_list[] 仅 {len(minutes.todo_list)} 条，"
                    f"场景要求至少 {PROFILE.min_todo_items} 条可执行待办"
                ),
            )
        )

    return issues
