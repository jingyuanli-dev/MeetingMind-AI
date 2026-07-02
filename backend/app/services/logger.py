import json
import logging
from typing import Any

from app.config import LOG_DIR

_CONFIGURED: set[str] = set()
_AGENT_LOGGER = logging.getLogger("app.agent.pipeline")
_ERROR_LOGGER = logging.getLogger("app.agent.error")


def _configure_file_logger(name: str, logger: logging.Logger, log_filename: str) -> None:
    if name in _CONFIGURED:
        return
    _CONFIGURED.add(name)

    handler = logging.FileHandler(LOG_DIR / log_filename, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_agent_node(function: str, node: str, data: dict[str, Any] | None = None) -> None:
    """格式：函数 - 关键节点 - 关键数据"""
    _configure_file_logger("agent", _AGENT_LOGGER, "agent.log")
    payload = json.dumps(data or {}, ensure_ascii=False, default=str)
    _AGENT_LOGGER.info("%s - %s - %s", function, node, payload)


def log_pipeline_error(
    meeting_id: str,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> None:
    _configure_file_logger("error", _ERROR_LOGGER, "error.log")
    payload = {
        "meeting_id": meeting_id,
        "code": code,
        "message": message,
        "details": details or {},
    }
    _ERROR_LOGGER.info("%s", json.dumps(payload, ensure_ascii=False, default=str))
