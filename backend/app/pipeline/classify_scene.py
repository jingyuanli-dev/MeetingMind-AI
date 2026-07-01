from dataclasses import dataclass
from typing import Literal

from app.models.task import ProgressCallback
from app.services.llm_client import LLMClient

CONFIDENCE_THRESHOLD = 0.7

PROGRESS_SYNC_KEYWORDS = ("进度", "阻塞", "sprint", "站会")
TECH_REVIEW_KEYWORDS = ("评审", "方案", "架构", "技术选型")


@dataclass
class SceneClassification:
    scene_id: str
    confidence: float
    source: Literal["user", "rule", "llm"]


async def classify_scene(
    text: str,
    *,
    scene: str | None = None,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
) -> SceneClassification:
    if on_progress:
        on_progress("stage", {"name": "classifying", "progress": 18})

    if scene:
        result = SceneClassification(scene_id=scene, confidence=1.0, source="user")
        _emit_classified(on_progress, result)
        return result

    rule = _match_rules(text)
    if rule:
        _emit_classified(on_progress, rule)
        return rule

    if on_progress:
        on_progress("stage", {"name": "classifying", "progress": 22})

    resp = await llm.chat_json(
        "你是会议场景分类器。返回 JSON: {scene_id, confidence}。scene_id 为 progress_sync/tech_review/general。",
        f"classify:\n{text[:3000]}",
    )
    scene_id = resp.get("scene_id", "general")
    confidence = float(resp.get("confidence", 0.5))
    if confidence < CONFIDENCE_THRESHOLD:
        scene_id = "general"
        confidence = min(confidence, 0.6)

    result = SceneClassification(scene_id=scene_id, confidence=confidence, source="llm")
    _emit_classified(on_progress, result)
    return result


def _match_rules(text: str) -> SceneClassification | None:
    # ponytail: 评审/技术选型优先于泛化的「进度」，避免 tech_review 转写误命中
    if "评审" in text or "技术选型" in text:
        return SceneClassification("tech_review", 0.85, "rule")
    if any(k in text for k in PROGRESS_SYNC_KEYWORDS):
        return SceneClassification("progress_sync", 0.85, "rule")
    if any(k in text for k in ("方案", "架构")):
        return SceneClassification("tech_review", 0.85, "rule")
    return None


def _emit_classified(on_progress: ProgressCallback | None, result: SceneClassification) -> None:
    if on_progress:
        on_progress("stage", {"name": "classifying", "progress": 25})
        on_progress(
            "classified_scene",
            {"scene_id": result.scene_id, "confidence": result.confidence},
        )
