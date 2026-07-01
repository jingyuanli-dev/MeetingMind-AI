from pathlib import Path

import pytest

from app.pipeline.extract_minutes import extract_minutes
from app.services.llm_client import MockLLM

ROOT = Path(__file__).resolve().parents[2]
MOCK_DIR = ROOT / "data" / "mock_transcripts"


@pytest.mark.asyncio
async def test_progress_sync():
    text = (MOCK_DIR / "progress_sync.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "progress_sync"
    assert len(minutes.action_items) >= 1


@pytest.mark.asyncio
async def test_tech_review():
    text = (MOCK_DIR / "tech_review.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "tech_review"
    assert len(minutes.decisions) >= 1


@pytest.mark.asyncio
async def test_general_fallback():
    text = (MOCK_DIR / "general_mixed.txt").read_text(encoding="utf-8")
    minutes = await extract_minutes(text, llm=MockLLM())
    assert minutes.scene_id == "general"
    assert minutes.participants
    assert minutes.key_points
    assert minutes.action_items
    assert minutes.decisions
