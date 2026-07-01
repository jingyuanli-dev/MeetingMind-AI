from typing import Literal

from pydantic import BaseModel


class Participant(BaseModel):
    name: str
    role: str | None = None
    confidence: float = 1.0
    original_content: str | None = None


class DiscussionPoint(BaseModel):
    topic: str | None = None
    point: str
    speaker: str | None = None
    original_content: str | None = None


class ActionItem(BaseModel):
    description: str
    owner: str | None = None
    due_date: str | None = None
    status: Literal["confirmed", "tentative"] = "tentative"
    original_content: str | None = None


class Decision(BaseModel):
    decision: str
    status: Literal["proposed", "confirmed"] = "proposed"
    proposer: str | None = None
    original_content: str | None = None


class MeetingMinutes(BaseModel):
    title: str | None = None
    scene_id: str
    industry: str = "software_dev"
    participants: list[Participant]
    key_points: list[DiscussionPoint]
    action_items: list[ActionItem]
    decisions: list[Decision]
    metadata: dict = {}
