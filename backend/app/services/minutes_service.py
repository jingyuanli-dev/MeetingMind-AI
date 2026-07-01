import logging
from pathlib import Path

from app.config import INDUSTRY
from app.pipeline.extract_minutes import extract_minutes
from app.pipeline.merge_and_validate import PipelineValidationError
from app.services.asr_service import create_asr_service
from app.services.llm_client import create_llm_client
from app.services.task_manager import task_manager
from app.services.transcript_parser import parse_transcript

logger = logging.getLogger(__name__)


class MinutesService:
    def __init__(self) -> None:
        self._asr = create_asr_service()
        self._llm = create_llm_client()

    async def generate_minutes(self, meeting_id: str) -> None:
        task = task_manager.get(meeting_id)
        if not task:
            return

        def on_progress(event: str, payload: dict) -> None:
            task_manager.emit_progress(meeting_id, event, payload)

        try:
            path = Path(task.file_path)
            if task.file_type == "audio":
                transcript = await self._asr.transcribe(path, on_progress)
            else:
                transcript = parse_transcript(path)

            minutes = await extract_minutes(
                transcript,
                scene=task.scene,
                industry=INDUSTRY,
                llm=self._llm,
                on_progress=on_progress,
            )
            task_manager.mark_complete(meeting_id, minutes)
            task_manager.emit_progress(
                meeting_id,
                "complete",
                {"meeting_id": meeting_id, "minutes": minutes.model_dump()},
            )
        except PipelineValidationError as e:
            self._emit_error(meeting_id, "pipeline_failed", str(e))
        except ValueError as e:
            if str(e) == "audio_too_large":
                self._emit_error(meeting_id, "audio_too_large", "语音文件超过大小限制")
            else:
                self._emit_error(meeting_id, "pipeline_failed", str(e))
        except Exception as e:
            logger.exception("Minutes generation failed for %s", meeting_id)
            code = "asr_failed" if task.file_type == "audio" else "pipeline_failed"
            self._emit_error(meeting_id, code, str(e))

    def _emit_error(self, meeting_id: str, code: str, message: str) -> None:
        task_manager.mark_error(meeting_id, code, message)
        task_manager.emit_progress(meeting_id, "error", {"code": code, "message": message})


minutes_service = MinutesService()
