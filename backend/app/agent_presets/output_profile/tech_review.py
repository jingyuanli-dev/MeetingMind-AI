from app.agent.validators.validation_issue import ValidationIssue
from app.agent_presets.output_profile._types import OutputProfile
from app.models.meeting_minutes import MeetingMinutes

_TENTATIVE_MARKERS = ("暂定", "待确认", "尚未确定", "待定")

PROFILE = OutputProfile(
    require_decisions=True,
    decision_status_distinction=True,
)


def validate(minutes: MeetingMinutes, transcript: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if not minutes.decisions:
        issues.append(
            ValidationIssue(
                field="decisions",
                rule="required",
                message="decisions[] 为空：请从转写中提取至少一条明确决策或提议",
            )
        )

    if minutes.decisions:
        statuses = {decision.status for decision in minutes.decisions}
        if len(minutes.decisions) >= 2 and len(statuses) < 2:
            issues.append(
                ValidationIssue(
                    field="decisions",
                    rule="decision_status_distinction",
                    message=(
                        "decisions[] 须区分 proposed 与 confirmed："
                        "至少两条决策且 status 不能全部相同"
                    ),
                )
            )
        elif len(minutes.decisions) == 1:
            issues.append(
                ValidationIssue(
                    field="decisions",
                    rule="decision_status_distinction",
                    message=(
                        "decisions[] 须同时包含 proposed 与 confirmed："
                        "当前仅 1 条，请补充提议或已定结论"
                    ),
                )
            )

    for index, decision in enumerate(minutes.decisions):
        if decision.status != "confirmed":
            continue
        if not any(marker in decision.decision_content for marker in _TENTATIVE_MARKERS):
            continue
        issues.append(
            ValidationIssue(
                field="decisions",
                rule="status_contradiction",
                message=(
                    f"decisions[{index}]: 措辞含暂定/待确认但 status 为 confirmed，"
                    "请改为 proposed 或修正措辞"
                ),
                index=index,
                severity="error",
            )
        )

    return issues
