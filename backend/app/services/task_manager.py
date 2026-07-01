import asyncio

from app.models.meeting_minutes import MeetingMinutes
from app.models.task import ProgressCallback, TaskState, TaskStatus


class TaskManager:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskStatus] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def create(self, task: TaskStatus) -> None:
        self._tasks[task.meeting_id] = task
        self._locks[task.meeting_id] = asyncio.Lock()

    def get(self, meeting_id: str) -> TaskStatus | None:
        return self._tasks.get(meeting_id)

    def register_ws_callback(self, meeting_id: str, callback: ProgressCallback) -> None:
        task = self._tasks.get(meeting_id)
        if task:
            task.ws_callbacks.append(callback)

    def emit_progress(self, meeting_id: str, event: str, payload: dict) -> None:
        task = self._tasks.get(meeting_id)
        if not task:
            return
        if event == "stage":
            task.progress = payload.get("progress", task.progress)
        for cb in list(task.ws_callbacks):
            cb(event, payload)

    def try_start_pipeline(self, meeting_id: str) -> bool:
        """Return True if this caller should run the pipeline."""
        task = self._tasks.get(meeting_id)
        if not task or task.state != TaskState.PENDING:
            return False
        task.state = TaskState.RUNNING
        return True

    def mark_complete(self, meeting_id: str, minutes: MeetingMinutes) -> None:
        task = self._tasks[meeting_id]
        task.state = TaskState.COMPLETE
        task.minutes = minutes
        task.progress = 100

    def mark_error(self, meeting_id: str, code: str, message: str) -> None:
        task = self._tasks[meeting_id]
        task.state = TaskState.ERROR
        task.error = {"code": code, "message": message}


task_manager = TaskManager()
