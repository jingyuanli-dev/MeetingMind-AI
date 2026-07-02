import logging
import traceback
from pathlib import Path

from app.config import INDUSTRY
from app.agent import extract_minutes
from app.agent.error_log import log_pipeline_error
from app.agent.merge_and_validate import PipelineValidationError
from app.services.llm_client import create_llm_client
from app.services.task_manager import task_manager
from app.services.transcript_parser import parse_transcript

logger = logging.getLogger(__name__)


class MinutesService:
    def __init__(self) -> None:
        self._llm = create_llm_client()

    async def generate_minutes(self, meeting_id: str) -> None:
        task = task_manager.get(meeting_id)
        if not task:
            return

        def on_progress(event: str, payload: dict) -> None:
            task_manager.emit_progress(meeting_id, event, payload)

        try:
            path = Path(task.file_path)
            transcript = parse_transcript(path)

            minutes = await extract_minutes(
                transcript,
                scene=task.scene,
                industry=INDUSTRY,
                llm=self._llm,
                on_progress=on_progress,
                source_format=path.suffix.lower(),
            )
            task_manager.mark_complete(meeting_id, minutes)
            task_manager.emit_progress(
                meeting_id,
                "complete",
                {"meeting_id": meeting_id, "minutes": minutes.model_dump()},
            )
        except PipelineValidationError as e:
            details = {"field": e.field, **e.details}
            if e.issues and "issues" not in details:
                details["issues"] = [
                    {
                        "field": issue.field,
                        "rule": issue.rule,
                        "message": issue.message,
                        "index": issue.index,
                    }
                    for issue in e.issues
                ]
            log_pipeline_error(meeting_id, "pipeline_failed", str(e), details)
            self._emit_error(meeting_id, "pipeline_failed", str(e))
        except Exception as e:
            logger.exception("Minutes generation failed for %s", meeting_id)
            log_pipeline_error(
                meeting_id,
                "pipeline_failed",
                str(e),
                {"traceback": traceback.format_exc()},
            )
            self._emit_error(meeting_id, "pipeline_failed", str(e))

    def _emit_error(self, meeting_id: str, code: str, message: str) -> None:
        task_manager.mark_error(meeting_id, code, message)
        task_manager.emit_progress(meeting_id, "error", {"code": code, "message": message})


minutes_service = MinutesService()
