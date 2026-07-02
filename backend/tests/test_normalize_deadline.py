from datetime import date

from app.agent.normalize_deadline import normalize_deadline, normalize_todo_deadlines
from app.models.meeting_minutes import TodoList

REF = date(2026, 7, 2)  # Thursday


def test_normalize_deadline_none_and_empty():
    assert normalize_deadline(None, REF) is None
    assert normalize_deadline("", REF) is None
    assert normalize_deadline("   ", REF) is None


def test_normalize_deadline_already_standard():
    assert normalize_deadline("2026-07-02", REF) == "2026-07-02"
    assert normalize_deadline("2026-07-02 18:00", REF) == "2026-07-02 18:00"


def test_normalize_deadline_today_afternoon_mixed():
    assert normalize_deadline("今天 afternoon", REF) == "2026-07-02 18:00"
    assert normalize_deadline("today 20:00", REF) == "2026-07-02 20:00"
    assert normalize_deadline("今天 12:00", REF) == "2026-07-02 12:00"


def test_normalize_deadline_tomorrow_morning():
    assert normalize_deadline("明天上午", REF) == "2026-07-03 12:00"


def test_normalize_deadline_this_week_friday():
    assert normalize_deadline("本周五", REF) == "2026-07-03"


def test_normalize_deadline_next_week_friday():
    assert normalize_deadline("下周五", REF) == "2026-07-10"


def test_normalize_deadline_unparseable_keeps_original():
    assert normalize_deadline("明天站会前", REF) == "明天站会前"


def test_normalize_todo_deadlines_batch():
    todos = [
        TodoList(task="A", deadline="today 20:00"),
        TodoList(task="B", deadline=None),
    ]
    normalized = normalize_todo_deadlines(todos, REF)
    assert normalized[0].deadline == "2026-07-02 20:00"
    assert normalized[1].deadline is None
