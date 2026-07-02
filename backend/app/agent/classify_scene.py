from dataclasses import dataclass
from typing import Literal

from app.services.logger import log_agent_node
from app.models.task import ProgressCallback
from app.services.llm_client import LLMClient, build_llm_delta

CONFIDENCE_THRESHOLD = 0.7
RULE_CONFIDENCE = 0.85

TECH_REVIEW_PRIORITY_KEYWORDS = ("评审", "技术选型")
TECH_REVIEW_GENERAL_KEYWORDS = ("方案", "架构")
TECH_REVIEW_KEYWORDS = TECH_REVIEW_PRIORITY_KEYWORDS + TECH_REVIEW_GENERAL_KEYWORDS

PROGRESS_SYNC_KEYWORDS = ("进度", "阻塞", "sprint", "站会")

# ponytail: 评审/技术选型优先于泛化的「进度」，避免 tech_review 转写误命中 progress_sync
_SCENE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tech_review", TECH_REVIEW_PRIORITY_KEYWORDS),
    ("progress_sync", PROGRESS_SYNC_KEYWORDS),
    ("tech_review", TECH_REVIEW_GENERAL_KEYWORDS),
)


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

    log_agent_node(
        "classify_scene",
        "start",
        {"user_scene": scene, "text_len": len(text)},
    )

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
        on_delta=build_llm_delta(on_progress, "classify"),
        label="classify",
    )
    scene_id = resp.get("scene_id", "general")
    confidence = float(resp.get("confidence", 0.5))
    if confidence < CONFIDENCE_THRESHOLD:
        scene_id = "general"
        confidence = min(confidence, 0.6)

    result = SceneClassification(scene_id=scene_id, confidence=confidence, source="llm")
    _emit_classified(on_progress, result)
    return result


def _has_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(k in text for k in keywords)


def _match_rules(text: str) -> SceneClassification | None:
    for scene_id, keywords in _SCENE_RULES:
        if _has_keyword(text, keywords):
            return SceneClassification(scene_id, RULE_CONFIDENCE, "rule")
    return None


def _emit_classified(on_progress: ProgressCallback | None, result: SceneClassification) -> None:
    log_agent_node(
        "classify_scene",
        "complete",
        {
            "scene_id": result.scene_id,
            "confidence": result.confidence,
            "source": result.source,
        },
    )
    if on_progress:
        on_progress("stage", {"name": "classifying", "progress": 25})
        on_progress(
            "classified_scene",
            {"scene_id": result.scene_id, "confidence": result.confidence},
        )
