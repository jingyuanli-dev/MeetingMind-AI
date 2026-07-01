from typing import Literal

from pydantic import BaseModel


class Participant(BaseModel):
    name: str
    role: str | None = None
    department: str | None = None
    confidence: float = 1.0


class KeyPoint(BaseModel):
    topic: str | None = None
    point: str
    speaker: str | None = None
    original_content: str | None = None


class TodoList(BaseModel):
    task: str
    owner: str | None = None
    deadline: str | None = None
    status: Literal["confirmed", "tentative"] | None = None
    original_content: str | None = None


class Decision(BaseModel):
    decision_content: str
    proposer: str | None = None
    status: Literal["proposed", "confirmed"] = "proposed"
    original_content: str | None = None


class MeetingMinutes(BaseModel):
    type: str | None = None
    started: str | None = None
    time: str | None = None
    title: str | None = None
    scene_id: str
    industry: str = "software_dev"
    participants: list[Participant]
    key_points: list[KeyPoint]
    todo_list: list[TodoList]
    decisions: list[Decision]
    extra_info: dict = {}
