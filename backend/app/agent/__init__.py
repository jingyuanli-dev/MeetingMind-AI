from app.config import INDUSTRY
from app.models.meeting_minutes import MeetingMinutes
from app.models.task import ProgressCallback
from app.agent import extractors
from app.services.logger import log_agent_node
from app.agent.classify_scene import classify_scene
from app.agent.merge_and_validate import merge_and_validate
from app.agent.preprocess_transcript import preprocess_transcript
from app.agent_presets.scene_configs import get_scene_config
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
    log_agent_node(
        "extract_minutes",
        "start",
        {
            "scene": scene,
            "industry": industry,
            "source_format": source_format,
            "transcript_len": len(transcript),
        },
    )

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

    extracted = await extractors.extract_meeting_minutes(
        preprocessed, scene_config, industry, llm, on_progress, 40
    )

    minutes = await merge_and_validate(
        scene_id=classification.scene_id,
        industry=industry,
        participants=extracted.participants,
        key_points=extracted.key_points,
        todo_list=extracted.todo_list,
        decisions=extracted.decisions,
        transcript=preprocessed.text,
        preprocessed=preprocessed,
        scene_config=scene_config,
        llm=llm,
        on_progress=on_progress,
    )

    log_agent_node(
        "extract_minutes",
        "complete",
        {
            "scene_id": minutes.scene_id,
            "participants": len(minutes.participants),
            "key_points": len(minutes.key_points),
            "todo_list": len(minutes.todo_list),
            "decisions": len(minutes.decisions),
        },
    )
    return minutes
