import logging
from pathlib import Path
from typing import Protocol

from openai import AsyncOpenAI

from app.config import ASR_MAX_BYTES, ASR_MODEL, ASR_PROVIDER, OPENAI_API_KEY

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[3]
MOCK_DIR = ROOT / "data" / "mock_transcripts"


class ASRService(Protocol):
    async def transcribe(self, audio_path: Path, on_progress=None) -> str: ...


class WhisperASR:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=OPENAI_API_KEY)

    async def transcribe(self, audio_path: Path, on_progress=None) -> str:
        if audio_path.stat().st_size > ASR_MAX_BYTES:
            raise ValueError("audio_too_large")
        if on_progress:
            on_progress("stage", {"name": "asr", "progress": 10})
        with open(audio_path, "rb") as f:
            resp = await self._client.audio.transcriptions.create(
                model=ASR_MODEL,
                file=f,
            )
        if on_progress:
            on_progress("stage", {"name": "asr", "progress": 100})
        return resp.text


class MockASR:
    async def transcribe(self, audio_path: Path, on_progress=None) -> str:
        if on_progress:
            on_progress("stage", {"name": "asr", "progress": 0})
        text = _load_companion_text(audio_path)
        if on_progress:
            on_progress("stage", {"name": "asr", "progress": 100})
        return text


def _load_companion_text(audio_path: Path) -> str:
    companion = audio_path.with_suffix(".txt")
    if companion.exists():
        return companion.read_text(encoding="utf-8-sig").strip()
    for name in ("progress_sync.txt", "tech_review.txt", "general_mixed.txt"):
        fixture = MOCK_DIR / name
        if fixture.exists():
            return fixture.read_text(encoding="utf-8-sig").strip()
    return (
        "张三（产品经理）：本周 sprint 站会开始。\n"
        "李四：登录模块联调被阻塞了，后端接口得周五前给。\n"
        "王五负责周五前把登录接口联调完。"
    )


def create_asr_service() -> ASRService:
    if ASR_PROVIDER == "mock":
        return MockASR()
    return WhisperASR()
