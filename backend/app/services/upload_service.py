import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app import config
from app.models.task import TaskState, TaskStatus
from app.services.task_manager import task_manager


class UploadService:
    async def save_upload(
        self,
        file: UploadFile,
        scene: str | None = None,
    ) -> str:
        ext = Path(file.filename or "").suffix.lower()
        if ext not in config.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "invalid_file_type",
                    "message": "不支持的文件类型，允许：.txt .srt",
                },
            )

        content = await file.read()
        size = len(content)

        if size > config.UPLOAD_MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail={
                    "code": "file_too_large",
                    "message": f"文档超过 {config.UPLOAD_MAX_SIZE_MB}MB 限制",
                },
            )

        meeting_id = str(uuid.uuid4())
        dest = config.UPLOAD_DIR / f"{meeting_id}{ext}"
        dest.write_bytes(content)

        task_manager.create(
            TaskStatus(
                meeting_id=meeting_id,
                file_path=str(dest),
                file_type="document",
                scene=scene,
                state=TaskState.PENDING,
            )
        )
        return meeting_id


upload_service = UploadService()
