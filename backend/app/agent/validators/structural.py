from typing import Any

from pydantic import ValidationError

from app.models.meeting_minutes import Decision, MeetingMinutes
from app.agent.normalize_deadline import STANDARD_DEADLINE_RE
from app.agent.validators.validation_issue import ValidationIssue

_TENTATIVE_MARKERS = ("暂定", "待确认", "待讨论", "可能", "考虑中")
_CONFIRMED_MARKERS = ("已确认", "已定", "确定采用", "最终决定")

_TOP_LEVEL_FIELDS = frozenset({"participants", "key_points", "todo_list", "decisions"})


def _field_from_error_loc(loc: tuple[Any, ...]) -> str:
    for part in loc:
        if isinstance(part, str) and part in _TOP_LEVEL_FIELDS:
            return part
    return "unknown"


def validate_structure(
    minutes: MeetingMinutes,
    transcript: str,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    transcript_lower = transcript.lower()

    issues.extend(_validate_item_fields(minutes, transcript_lower))
    issues.extend(_validate_owner_alignment(minutes))
    issues.extend(_validate_deadline_format(minutes))
    issues.extend(_validate_schema(minutes))
    return issues


def _validate_item_fields(
    minutes: MeetingMinutes,
    transcript_lower: str,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for index, item in enumerate(minutes.key_points):
        if not item.point.strip():
            issues.append(
                ValidationIssue(
                    field="key_points",
                    rule="required_field",
                    message=f"key_points[{index}].point 不能为空",
                    index=index,
                )
            )
        issues.extend(
            _validate_original_content("key_points", index, item.original_content, transcript_lower)
        )

    for index, item in enumerate(minutes.todo_list):
        if not item.task.strip():
            issues.append(
                ValidationIssue(
                    field="todo_list",
                    rule="required_field",
                    message=f"todo_list[{index}].task 不能为空",
                    index=index,
                )
            )
        issues.extend(
            _validate_original_content("todo_list", index, item.original_content, transcript_lower)
        )

    for index, item in enumerate(minutes.decisions):
        if not item.decision_content.strip():
            issues.append(
                ValidationIssue(
                    field="decisions",
                    rule="required_field",
                    message=f"decisions[{index}].decision_content 不能为空",
                    index=index,
                )
            )
        issues.extend(
            _validate_original_content(
                "decisions", index, item.original_content, transcript_lower
            )
        )
        issues.extend(_validate_decision_status_wording(index, item))

    return issues


def _validate_original_content(
    field: str,
    index: int,
    original_content: str | None,
    transcript_lower: str,
) -> list[ValidationIssue]:
    if not original_content:
        return []
    if original_content.lower() not in transcript_lower:
        return [
            ValidationIssue(
                field=field,  # type: ignore[arg-type]
                rule="original_content",
                message=(
                    f"{field}[{index}].original_content 未在转写中找到对应子串，"
                    "请引用原文片段"
                ),
                index=index,
            )
        ]
    return []


def _validate_decision_status_wording(index: int, decision: Decision) -> list[ValidationIssue]:
    content = decision.decision_content
    has_tentative = any(marker in content for marker in _TENTATIVE_MARKERS)
    has_confirmed = any(marker in content for marker in _CONFIRMED_MARKERS)
    if decision.status == "confirmed" and has_tentative and not has_confirmed:
        return [
            ValidationIssue(
                field="decisions",
                rule="status_wording_mismatch",
                message=(
                    f"decisions[{index}] 措辞含暂定/待确认但 status=confirmed，"
                    "请改为 proposed 或修正措辞"
                ),
                index=index,
                severity="warning",
            )
        ]
    if decision.status == "proposed" and has_confirmed and not has_tentative:
        return [
            ValidationIssue(
                field="decisions",
                rule="status_wording_mismatch",
                message=(
                    f"decisions[{index}] 措辞已确认但 status=proposed，"
                    "请改为 confirmed 或修正措辞"
                ),
                index=index,
                severity="warning",
            )
        ]
    return []


def _validate_owner_alignment(minutes: MeetingMinutes) -> list[ValidationIssue]:
    if not minutes.participants:
        return []
    participant_names = [participant.name.strip().lower() for participant in minutes.participants]
    issues: list[ValidationIssue] = []
    for index, todo in enumerate(minutes.todo_list):
        owner = (todo.owner or "").strip()
        if not owner:
            continue
        owner_lower = owner.lower()
        if not any(
            owner_lower in name or name in owner_lower for name in participant_names if name
        ):
            issues.append(
                ValidationIssue(
                    field="todo_list",
                    rule="owner_alignment",
                    message=(
                        f"todo_list[{index}].owner「{owner}」"
                        "未在 participants.name 中找到对应参会人"
                    ),
                    index=index,
                    severity="warning",
                )
            )
    return issues


def _validate_deadline_format(minutes: MeetingMinutes) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for index, todo in enumerate(minutes.todo_list):
        deadline = (todo.deadline or "").strip()
        if not deadline:
            continue
        if STANDARD_DEADLINE_RE.match(deadline):
            continue
        issues.append(
            ValidationIssue(
                field="todo_list",
                rule="deadline_format",
                message=(
                    f"todo_list[{index}].deadline「{deadline}」"
                    "未符合 YYYY-MM-DD 或 YYYY-MM-DD HH:mm 格式"
                ),
                index=index,
                severity="warning",
            )
        )
    return issues


def _validate_schema(minutes: MeetingMinutes) -> list[ValidationIssue]:
    try:
        MeetingMinutes.model_validate(minutes.model_dump())
    except ValidationError as exc:
        issues: list[ValidationIssue] = []
        for error in exc.errors():
            loc = tuple(error.get("loc", ()))
            field = _field_from_error_loc(loc)
            loc_text = ".".join(str(part) for part in loc) or "root"
            message = error.get("msg", "Schema 校验失败")
            if field == "unknown":
                message = f"MeetingMinutes Schema 校验失败（loc={loc_text}）：{message}"
            else:
                message = f"MeetingMinutes Schema 校验失败：{message}"
            issues.append(
                ValidationIssue(
                    field=field,  # type: ignore[arg-type]
                    rule="schema",
                    message=message,
                )
            )
        return issues or [
            ValidationIssue(
                field="unknown",
                rule="schema",
                message="MeetingMinutes Schema 校验失败",
            )
        ]
    return []


