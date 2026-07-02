from app.agent.validators.text_utils import is_duplicate_text
from app.agent.validators.validation_issue import ValidationIssue
from app.models.meeting_minutes import MeetingMinutes


def validate_semantic_rules(minutes: MeetingMinutes) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for kp_index, key_point in enumerate(minutes.key_points):
        for dec_index, decision in enumerate(minutes.decisions):
            if is_duplicate_text(key_point.point, decision.decision_content):
                issues.append(
                    ValidationIssue(
                        field="key_points",
                        rule="cross_field_duplicate",
                        message=(
                            f"key_points[{kp_index}] 与 decisions[{dec_index}] 内容重复，"
                            "保留决策，将要点改写为讨论过程描述"
                        ),
                        index=kp_index,
                    )
                )

    for todo_index, todo in enumerate(minutes.todo_list):
        for dec_index, decision in enumerate(minutes.decisions):
            if is_duplicate_text(todo.task, decision.decision_content):
                issues.append(
                    ValidationIssue(
                        field="todo_list",
                        rule="cross_field_duplicate",
                        message=(
                            f"todo_list[{todo_index}] 与 decisions[{dec_index}] 内容重复，"
                            "待办已是定论，移入 decisions 或改写为行动项"
                        ),
                        index=todo_index,
                    )
                )

    return issues
