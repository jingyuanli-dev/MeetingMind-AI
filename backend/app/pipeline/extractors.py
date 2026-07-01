from app.models.domain import (
    ActionItem,
    Decision,
    DiscussionPoint,
    Participant,
)
from app.models.task import ProgressCallback
from app.pipeline.preprocess_transcript import PreprocessedTranscript
from app.profiles.scene_configs import SceneConfig
from app.profiles.software_dev import get_prompt_addon
from app.services.llm_client import LLMClient

JSON_INSTRUCTION = (
    "返回 JSON，各实体必须含 original_content 引用原文子串。"
)


async def extract_participants(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None,
    progress: int,
) -> list[Participant]:
    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})
    system = f"{scene_config.prompt_template}\n{get_prompt_addon(industry)}\n提取参会人 participants[]。{JSON_INSTRUCTION}"
    user = preprocessed.chunks[0]
    data = await llm.chat_json(system, user)
    items = [Participant.model_validate(p) for p in data.get("participants", [])]
    if on_progress:
        on_progress("partial_participants", {"participants": [p.model_dump() for p in items]})
    return items


async def extract_key_points(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None,
    progress: int,
) -> list[DiscussionPoint]:
    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})
    system = f"{scene_config.prompt_template}\n{get_prompt_addon(industry)}\n提取讨论要点 key_points[]。{JSON_INSTRUCTION}"
    user = preprocessed.chunks[0]
    data = await llm.chat_json(system, user)
    items = [DiscussionPoint.model_validate(k) for k in data.get("key_points", [])]
    if on_progress:
        on_progress("partial_key_points", {"key_points": [k.model_dump() for k in items]})
    return items


async def extract_action_items(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None,
    progress: int,
) -> list[ActionItem]:
    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})
    system = f"{scene_config.prompt_template}\n{get_prompt_addon(industry)}\n提取待办 action_items[]。{JSON_INSTRUCTION}"
    user = preprocessed.chunks[0]
    data = await llm.chat_json(system, user)
    items = [ActionItem.model_validate(a) for a in data.get("action_items", [])]
    if on_progress:
        on_progress("partial_action_items", {"action_items": [a.model_dump() for a in items]})
    return items


async def extract_decisions(
    preprocessed: PreprocessedTranscript,
    scene_config: SceneConfig,
    industry: str,
    llm: LLMClient,
    on_progress: ProgressCallback | None,
    progress: int,
) -> list[Decision]:
    if on_progress:
        on_progress("stage", {"name": "extracting", "progress": progress})
    system = f"{scene_config.prompt_template}\n{get_prompt_addon(industry)}\n提取决策 decisions[]。{JSON_INSTRUCTION}"
    user = preprocessed.chunks[0]
    data = await llm.chat_json(system, user)
    items = [Decision.model_validate(d) for d in data.get("decisions", [])]
    if on_progress:
        on_progress("partial_decisions", {"decisions": [d.model_dump() for d in items]})
    return items
