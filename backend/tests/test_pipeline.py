from pathlib import Path

import pytest

from app.agent import extract_minutes
from app.agent.extractors import extract_meeting_minutes
from app.agent.preprocess_transcript import MAX_CHARS, preprocess_transcript
from app.agent_presets.scene_configs import get_scene_config
from app.services.llm_client import MockLLM

ROOT = Path(__file__).resolve().parents[2]
MOCK_DIR = ROOT / "data" / "mock_transcripts"


@pytest.mark.asyncio
async def test_progress_sync():
    text = (MOCK_DIR / "progress_sync.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "progress_sync"
    assert len(minutes.todo_list) >= 1


@pytest.mark.asyncio
async def test_tech_review():
    text = (MOCK_DIR / "tech_review.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "tech_review"
    assert len(minutes.decisions) >= 1


def _long_srt(first_speaker: str, first_text: str, second_speaker: str, second_text: str) -> str:
    return f"""1
00:00:00,000 --> 00:00:05,000
{first_speaker}：{first_text}

2
00:00:00,500 --> 00:00:05,500
{second_speaker}：{second_text}
"""


def _pad_to_force_second_chunk(second_speaker: str, second_text: str) -> str:
    second_line = f"{second_speaker}：{second_text}"
    pad_len = MAX_CHARS - len("主持人：") - 1 - len(second_line) + 1
    return "进" * pad_len


@pytest.mark.asyncio
async def test_extract_meeting_minutes_map_reduce_merges_chunks():
    marker = "后半段独特内容应在第二块中被提取"
    pad = _pad_to_force_second_chunk("后端", marker)
    raw = _long_srt("主持人", pad, "后端", marker)
    preprocessed = preprocess_transcript(raw, source_format=".srt")
    assert len(preprocessed.chunks) > 1

    scene_config = get_scene_config("general")
    fields = await extract_meeting_minutes(
        preprocessed, scene_config, "software_dev", MockLLM(), None, 55
    )
    originals = [kp.original_content or "" for kp in fields.key_points]
    assert len(fields.key_points) >= 2
    assert any(marker in oc for oc in originals)


@pytest.mark.asyncio
async def test_extract_meeting_minutes_emits_partials():
    marker = "后半段独特内容应在第二块中被提取"
    pad = _pad_to_force_second_chunk("后端", marker)
    raw = _long_srt("主持人", pad, "后端", marker)
    preprocessed = preprocess_transcript(raw, source_format=".srt")
    events: list[str] = []

    def on_progress(event: str, _data: dict) -> None:
        events.append(event)

    scene_config = get_scene_config("general")
    await extract_meeting_minutes(
        preprocessed, scene_config, "software_dev", MockLLM(), on_progress, 55
    )
    required = {
        "partial_participants",
        "partial_key_points",
        "partial_todo_list",
        "partial_decisions",
    }
    assert required.issubset(set(events))
    assert events.count("partial_key_points") >= 2


@pytest.mark.asyncio
async def test_general_fallback():
    text = (MOCK_DIR / "general_mixed.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "general"
    assert minutes.participants
    assert minutes.key_points
    assert minutes.todo_list
    assert minutes.decisions
