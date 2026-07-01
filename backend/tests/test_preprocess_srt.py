from pathlib import Path

from app.pipeline.preprocess_transcript import preprocess_transcript, strip_srt_timecodes

ROOT = Path(__file__).resolve().parents[2]
PROJECT_SRT = ROOT / "data" / "mock_transcripts" / "project.srt"


def test_strip_srt_timecodes_removes_timestamps():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    cleaned = strip_srt_timecodes(raw)
    assert "00:00:02" not in cleaned
    assert "-->" not in cleaned
    assert "主持人：" in cleaned


def test_preprocess_srt_keeps_speakers():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    result = preprocess_transcript(raw, source_format=".srt")
    assert "00:00:" not in result.text
    assert any("主持人" in s for s in result.speakers)
