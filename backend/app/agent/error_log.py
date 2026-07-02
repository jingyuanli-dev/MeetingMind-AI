import json
import logging
from typing import Any

from app.config import LOG_DIR

_CONFIGURED = False
_LOGGER = logging.getLogger("app.agent.error")


def _configure() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    log_file = LOG_DIR / "error.log"
    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False


def log_pipeline_error(
    meeting_id: str,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> None:
    _configure()
    payload = {
        "meeting_id": meeting_id,
        "code": code,
        "message": message,
        "details": details or {},
    }
    _LOGGER.info("%s", json.dumps(payload, ensure_ascii=False, default=str))
