from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel, Field

from app.models.domain import MeetingMinutes

ProgressCallback = Callable[[str, dict[str, Any]], None]


class TaskState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    ERROR = "error"


class TaskStatus(BaseModel):
    meeting_id: str
    file_path: str
    file_type: str  # "audio" | "document"
    scene: str | None = None
    state: TaskState = TaskState.PENDING
    progress: int = 0
    minutes: MeetingMinutes | None = None
    error: dict[str, str] | None = None
    ws_callbacks: list[ProgressCallback] = Field(default_factory=list)
