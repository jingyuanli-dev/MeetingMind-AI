from fastapi import APIRouter, File, Form, UploadFile

from app.models.request import UploadResponse
from app.services.upload_service import upload_service

router = APIRouter(prefix="/api")


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.post("/meetings/upload", response_model=UploadResponse)
async def upload_meeting(
    file: UploadFile = File(...),
    scene: str | None = Form(None),
) -> UploadResponse:
    meeting_id = await upload_service.save_upload(file, scene=scene)
    return UploadResponse(meeting_id=meeting_id)
