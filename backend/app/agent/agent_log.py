import json
import logging
from typing import Any

from app.config import LOG_DIR

_CONFIGURED = False
_LOGGER = logging.getLogger("app.agent.pipeline")


def _configure() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    log_file = LOG_DIR / "agent.log"
    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False


def log_agent_node(function: str, node: str, data: dict[str, Any] | None = None) -> None:
    """格式：函数 - 关键节点 - 关键数据"""
    _configure()
    payload = json.dumps(data or {}, ensure_ascii=False, default=str)
    _LOGGER.info("%s - %s - %s", function, node, payload)
