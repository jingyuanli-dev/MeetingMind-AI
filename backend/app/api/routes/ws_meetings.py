import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models.task import TaskState
from app.services.minutes_service import minutes_service
from app.services.task_manager import task_manager

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/meetings/{meeting_id}")
async def ws_meeting(websocket: WebSocket, meeting_id: str) -> None:
    task = task_manager.get(meeting_id)
    if not task:
        await websocket.accept()
        await websocket.send_json(
            {
                "event": "error",
                "payload": {
                    "code": "meeting_not_found",
                    "message": "会议任务不存在",
                },
            }
        )
        await websocket.close()
        return

    await websocket.accept()
    queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()

    def sync_callback(event: str, payload: dict) -> None:
        queue.put_nowait((event, payload))

    task_manager.register_ws_callback(meeting_id, sync_callback)

    if task.state == TaskState.COMPLETE and task.minutes:
        await websocket.send_json(
            {
                "event": "complete",
                "payload": {
                    "meeting_id": meeting_id,
                    "minutes": task.minutes.model_dump(),
                },
            }
        )
        return

    if task.state == TaskState.ERROR and task.error:
        await websocket.send_json({"event": "error", "payload": task.error})
        return

    if task.state == TaskState.RUNNING:
        await websocket.send_json(
            {
                "event": "error",
                "payload": {
                    "code": "pipeline_busy",
                    "message": "任务正在处理中，请勿重复连接",
                },
            }
        )
        await websocket.close()
        return

    gen_task: asyncio.Task | None = None
    if task_manager.try_start_pipeline(meeting_id):
        gen_task = asyncio.create_task(minutes_service.generate_minutes(meeting_id))

    async def send_event(event: str, payload: dict) -> bool:
        try:
            await websocket.send_json({"event": event, "payload": payload})
            return True
        except (WebSocketDisconnect, RuntimeError):
            return False

    async def keepalive() -> bool:
        try:
            await asyncio.wait_for(websocket.receive_text(), timeout=0.01)
        except asyncio.TimeoutError:
            return True
        except (WebSocketDisconnect, RuntimeError):
            return False
        return True

    try:
        while True:
            try:
                event, payload = await asyncio.wait_for(queue.get(), timeout=0.2)
            except asyncio.TimeoutError:
                if gen_task and gen_task.done():
                    while not queue.empty():
                        event, payload = queue.get_nowait()
                        if not await send_event(event, payload):
                            return
                        if event in ("complete", "error"):
                            return
                    final = task_manager.get(meeting_id)
                    if final and final.state == TaskState.COMPLETE and final.minutes:
                        await send_event(
                            "complete",
                            {
                                "meeting_id": meeting_id,
                                "minutes": final.minutes.model_dump(),
                            },
                        )
                    elif final and final.state == TaskState.ERROR and final.error:
                        await send_event("error", final.error)
                    break
                if not await keepalive():
                    break
                continue

            if not await send_event(event, payload):
                break
            if event in ("complete", "error"):
                break
    except WebSocketDisconnect:
        logger.info("WS disconnected for meeting %s", meeting_id)
    finally:
        if sync_callback in task.ws_callbacks:
            task.ws_callbacks.remove(sync_callback)
