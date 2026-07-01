from app.config import INDUSTRY
from app.models.meeting_minutes import MeetingMinutes
from app.models.task import ProgressCallback
from app.pipeline import extractors
from app.pipeline.classify_scene import classify_scene
from app.pipeline.merge_and_validate import merge_and_validate
from app.pipeline.preprocess_transcript import preprocess_transcript
from app.profiles.scene_configs import get_scene_config
from app.services.llm_client import LLMClient


async def extract_minutes(
    transcript: str,
    *,
    scene: str | None = None,
    industry: str = INDUSTRY,
    llm: LLMClient,
    on_progress: ProgressCallback | None = None,
    source_format: str | None = None,
) -> MeetingMinutes:
    preprocessed = preprocess_transcript(
        transcript, on_progress, source_format=source_format
    )

    classification = await classify_scene(
        preprocessed.text,
        scene=scene,
        llm=llm,
        on_progress=on_progress,
    )
    scene_config = get_scene_config(classification.scene_id)

    participants = await extractors.extract_participants(
        preprocessed, scene_config, industry, llm, on_progress, 40
    )
    key_points = await extractors.extract_key_points(
        preprocessed, scene_config, industry, llm, on_progress, 55
    )
    todo_list = await extractors.extract_todo_list(
        preprocessed, scene_config, industry, llm, on_progress, 70
    )
    decisions = await extractors.extract_decisions(
        preprocessed, scene_config, industry, llm, on_progress, 85
    )

    return await merge_and_validate(
        scene_id=classification.scene_id,
        industry=industry,
        participants=participants,
        key_points=key_points,
        todo_list=todo_list,
        decisions=decisions,
        transcript=preprocessed.text,
        preprocessed=preprocessed,
        scene_config=scene_config,
        llm=llm,
        on_progress=on_progress,
    )
