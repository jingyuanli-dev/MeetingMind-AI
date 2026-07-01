from typing import Literal

from pydantic import BaseModel

SceneOption = Literal["progress_sync", "tech_review", "general"]


class UploadResponse(BaseModel):
    meeting_id: str


class ErrorResponse(BaseModel):
    code: str
    message: str
