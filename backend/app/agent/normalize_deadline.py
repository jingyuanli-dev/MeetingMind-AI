import re
from datetime import date, timedelta

from app.models.meeting_minutes import TodoList

STANDARD_DEADLINE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?$")
EXPLICIT_TIME_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")

_WEEKDAY_OFFSETS = {
    "一": 0,
    "二": 1,
    "三": 2,
    "四": 3,
    "五": 4,
    "六": 5,
    "日": 6,
    "天": 6,
}

_RELATIVE_DAY_OFFSETS: tuple[tuple[str, int], ...] = (
    ("后天", 2),
    ("明天", 1),
    ("tomorrow", 1),
    ("今天", 0),
    ("today", 0),
)

_TIME_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("afternoon", "18:00"),
    ("morning", "12:00"),
    ("下午", "18:00"),
    ("上午", "12:00"),
)


def normalize_deadline(raw: str | None, reference_date: date) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    if STANDARD_DEADLINE_RE.match(text):
        return text

    lowered = text.lower()
    if _has_unparsed_remainder(text, lowered):
        return text

    target_date = _resolve_target_date(text, lowered, reference_date)
    target_time = _resolve_target_time(text, lowered)

    if target_date is None:
        # ponytail: regex-only parser; vague phrases like「站会前」stay as-is until rules expand.
        return text

    if target_time:
        return f"{target_date.isoformat()} {target_time}"
    return target_date.isoformat()


def normalize_todo_deadlines(
    todo_list: list[TodoList],
    reference_date: date,
) -> list[TodoList]:
    return [
        todo.model_copy(
            update={"deadline": normalize_deadline(todo.deadline, reference_date)},
        )
        for todo in todo_list
    ]


def _has_unparsed_remainder(text: str, lowered: str) -> bool:
    remainder = text
    for keyword, _ in _RELATIVE_DAY_OFFSETS:
        remainder = re.sub(re.escape(keyword), "", remainder, flags=re.IGNORECASE)
    for keyword, _ in _TIME_KEYWORDS:
        remainder = re.sub(re.escape(keyword), "", remainder, flags=re.IGNORECASE)
    remainder = EXPLICIT_TIME_RE.sub("", remainder)
    remainder = re.sub(r"(本|下)周[一二三四五六日天]", "", remainder)
    remainder = re.sub(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}", "", remainder)
    remainder = re.sub(r"\s+", "", remainder)
    remainder = remainder.strip(" ,，、")
    return bool(remainder)


def _resolve_target_date(text: str, lowered: str, reference_date: date) -> date | None:
    week_match = re.search(r"(本|下)周([一二三四五六日天])", text)
    if week_match:
        return _weekday_from_phrase(
            reference_date,
            week_match.group(1),
            week_match.group(2),
        )

    for keyword, offset in _RELATIVE_DAY_OFFSETS:
        if keyword in lowered or keyword in text:
            return reference_date + timedelta(days=offset)

    explicit_date = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", text)
    if explicit_date:
        year, month, day = map(int, explicit_date.groups())
        return date(year, month, day)

    return None


def _resolve_target_time(text: str, lowered: str) -> str | None:
    explicit = EXPLICIT_TIME_RE.search(text)
    if explicit:
        hour = int(explicit.group(1))
        minute = int(explicit.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}"

    for keyword, clock in _TIME_KEYWORDS:
        if keyword in lowered or keyword in text:
            return clock
    return None


def _weekday_from_phrase(reference_date: date, week_prefix: str, weekday_char: str) -> date:
    weekday_offset = _WEEKDAY_OFFSETS[weekday_char]
    monday = reference_date - timedelta(days=reference_date.weekday())
    target = monday + timedelta(days=weekday_offset)
    if week_prefix == "下":
        target += timedelta(days=7)
    return target
