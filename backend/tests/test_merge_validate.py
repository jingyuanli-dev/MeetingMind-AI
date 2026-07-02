import pytest

from app.agent.merge_and_validate import (
    PipelineValidationError,
    collect_validation_issues,
    merge_and_validate,
)
from app.agent.preprocess_transcript import preprocess_transcript
from app.agent_presets.scene_configs import get_scene_config
from app.models.meeting_minutes import (
    Decision,
    KeyPoint,
    MeetingMinutes,
    Participant,
    TodoList,
)
from app.services.llm_client import MockLLM

TRANSCRIPT = (
    "张架构：今天评审 WebSocket 方案。\n"
    "孙后端：建议采用方案 B。\n"
    "张架构：决议——已确认采用 WebSocket 流式方案。"
)


def _minutes(**overrides) -> MeetingMinutes:
    base = MeetingMinutes(
        scene_id="tech_review",
        industry="software_dev",
        participants=[Participant(name="张架构"), Participant(name="孙后端")],
        key_points=[
            KeyPoint(
                point="讨论 WebSocket 与 REST 方案",
                original_content="孙后端：建议采用方案 B。",
            )
        ],
        todo_list=[],
        decisions=[
            Decision(
                decision_content="采用 WebSocket 流式方案",
                status="confirmed",
                original_content="张架构：决议——已确认采用 WebSocket 流式方案。",
            ),
            Decision(
                decision_content="二期引入 MongoDB",
                status="proposed",
                original_content="张架构：提议中引入 MongoDB。",
            ),
        ],
        extra_info={},
    )
    for key, value in overrides.items():
        setattr(base, key, value)
    return base


def test_tech_review_missing_decisions():
    minutes = _minutes(decisions=[])
    issues = collect_validation_issues(minutes, get_scene_config("tech_review"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.severity == "error"]
    assert any(issue.field == "decisions" and issue.rule == "required" for issue in errors)


def test_general_empty_decisions_does_not_error():
    minutes = _minutes(scene_id="general", decisions=[])
    issues = collect_validation_issues(minutes, get_scene_config("general"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.severity == "error"]
    assert not any(issue.field == "decisions" and issue.rule == "required" for issue in errors)


def test_progress_sync_empty_todo_list_triggers_min_items():
    minutes = _minutes(scene_id="progress_sync", todo_list=[], decisions=[])
    issues = collect_validation_issues(minutes, get_scene_config("progress_sync"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.severity == "error"]
    assert any(issue.field == "todo_list" and issue.rule == "min_items" for issue in errors)


def test_decision_status_distinction_requires_both_statuses():
    minutes = _minutes(
        decisions=[
            Decision(
                decision_content="采用 WebSocket",
                status="confirmed",
                original_content="张架构：已确认采用 WebSocket 流式方案。",
            )
        ]
    )
    issues = collect_validation_issues(minutes, get_scene_config("tech_review"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.severity == "error"]
    assert any(issue.rule == "decision_status_distinction" for issue in errors)


def test_original_content_failure_includes_index():
    minutes = _minutes(
        decisions=[],
        key_points=[
            KeyPoint(
                point="讨论方案",
                original_content="这段文字不在转写中",
            )
        ],
    )
    issues = collect_validation_issues(minutes, get_scene_config("general"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.rule == "original_content"]
    assert len(errors) == 1
    assert errors[0].index == 0
    assert errors[0].field == "key_points"


def test_cross_field_duplicate_key_points_decisions():
    duplicate = "采用 WebSocket 流式方案"
    minutes = _minutes(
        key_points=[KeyPoint(point=duplicate, original_content="孙后端：建议采用方案 B。")],
        decisions=[
            Decision(
                decision_content=duplicate,
                status="confirmed",
                original_content="张架构：已确认采用 WebSocket 流式方案。",
            ),
            Decision(
                decision_content="引入 MongoDB",
                status="proposed",
                original_content="张架构：提议中引入 MongoDB。",
            ),
        ],
    )
    issues = collect_validation_issues(minutes, get_scene_config("tech_review"), TRANSCRIPT)
    errors = [issue for issue in issues if issue.rule == "cross_field_duplicate"]
    assert any(issue.field == "key_points" for issue in errors)


def test_owner_alignment_is_warning_only():
    minutes = _minutes(
        todo_list=[
            TodoList(
                task="完成 pipeline 骨架",
                owner="未知同事",
                original_content="孙后端：建议采用方案 B。",
            )
        ]
    )
    issues = collect_validation_issues(minutes, get_scene_config("tech_review"), TRANSCRIPT)
    warnings = [issue for issue in issues if issue.severity == "warning"]
    assert any(issue.rule == "owner_alignment" for issue in warnings)


class _RetryDecisionsLLM:
    def __init__(self) -> None:
        self.field_retry_calls = 0

    async def chat_json(self, system: str, user: str, **kwargs) -> dict:
        if "定向重提取" in system:
            self.field_retry_calls += 1
            return {
                "participants": [{"name": "张架构"}],
                "key_points": [{"point": "讨论方案", "original_content": "孙后端：建议采用方案 B。"}],
                "todo_list": [],
                "decisions": [
                    {
                        "decision_content": "采用 WebSocket 流式方案",
                        "status": "confirmed",
                        "original_content": "张架构：决议——已确认采用 WebSocket 流式方案。",
                    },
                    {
                        "decision_content": "讨论方案 B 的细节",
                        "status": "proposed",
                        "original_content": "孙后端：建议采用方案 B。",
                    },
                ],
            }
        return {}


class _AlwaysFailLLM:
    async def chat_json(self, system: str, user: str, **kwargs) -> dict:
        return {
            "participants": [{"name": "张架构"}],
            "key_points": [],
            "todo_list": [],
            "decisions": [],
        }


@pytest.mark.asyncio
async def test_field_retry_only_reextracts_failed_fields():
    minutes = _minutes(decisions=[])
    preprocessed = preprocess_transcript(TRANSCRIPT)
    llm = _RetryDecisionsLLM()
    result = await merge_and_validate(
        scene_id="tech_review",
        industry="software_dev",
        participants=minutes.participants,
        key_points=minutes.key_points,
        todo_list=minutes.todo_list,
        decisions=minutes.decisions,
        transcript=TRANSCRIPT,
        preprocessed=preprocessed,
        scene_config=get_scene_config("tech_review"),
        llm=llm,
    )
    assert llm.field_retry_calls == 1
    assert len(result.decisions) == 2


@pytest.mark.asyncio
async def test_circuit_breaker_after_max_retries(monkeypatch):
    monkeypatch.setattr("app.config.MAX_VALIDATION_RETRIES", 1)
    minutes = _minutes(decisions=[])
    preprocessed = preprocess_transcript(TRANSCRIPT)
    with pytest.raises(PipelineValidationError) as exc_info:
        await merge_and_validate(
            scene_id="tech_review",
            industry="software_dev",
            participants=minutes.participants,
            key_points=minutes.key_points,
            todo_list=minutes.todo_list,
            decisions=minutes.decisions,
            transcript=TRANSCRIPT,
            preprocessed=preprocessed,
            scene_config=get_scene_config("tech_review"),
            llm=_AlwaysFailLLM(),
        )
    assert exc_info.value.field == "decisions"
    assert exc_info.value.issues
    assert any(issue.field == "decisions" for issue in exc_info.value.issues)
    assert exc_info.value.details.get("failed_issues")


@pytest.mark.asyncio
async def test_warnings_written_to_extra_info():
    minutes = _minutes(
        todo_list=[
            TodoList(
                task="完成 pipeline",
                owner="未知同事",
                original_content="孙后端：建议采用方案 B。",
            )
        ]
    )
    preprocessed = preprocess_transcript(TRANSCRIPT)
    result = await merge_and_validate(
        scene_id="tech_review",
        industry="software_dev",
        participants=minutes.participants,
        key_points=minutes.key_points,
        todo_list=minutes.todo_list,
        decisions=minutes.decisions,
        transcript=TRANSCRIPT,
        preprocessed=preprocessed,
        scene_config=get_scene_config("tech_review"),
        llm=MockLLM(),
    )
    assert "validation_warnings" in result.extra_info
    assert any("owner" in warning for warning in result.extra_info["validation_warnings"])
