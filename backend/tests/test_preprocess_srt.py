import json
from pathlib import Path

from app.agent.preprocess_transcript import (
    MAX_CHARS,
    parse_srt_cues,
    preprocess_transcript,
    serialize_utterances_json,
)

ROOT = Path(__file__).resolve().parents[2]
PROJECT_SRT = ROOT / "data" / "mock_transcripts" / "project.srt"
TECH_REVIEW_TXT = ROOT / "data" / "mock_transcripts" / "tech_review.txt"


def test_parse_srt_cues_removes_timestamps():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    cues = parse_srt_cues(raw)
    assert cues
    for cue in cues:
        assert "00:00:" not in cue.text
        assert "-->" not in cue.text
    assert any("主持人" in cue.text for cue in cues)


def test_preprocess_srt_keeps_speakers():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    result = preprocess_transcript(raw, source_format=".srt")
    assert "00:00:" not in result.text
    assert any("主持人" in speaker for speaker in result.speakers)
    assert any(u.speaker == "主持人" for u in result.utterances)


def test_preprocess_srt_merges_same_speaker():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    cues = parse_srt_cues(raw)
    result = preprocess_transcript(raw, source_format=".srt")
    assert len(result.utterances) < len(cues)
    host_turn = next(
        u
        for u in result.utterances
        if u.speaker == "主持人" and "整体先说下" in u.text
    )
    assert "首先让产品这边" in host_turn.text


def test_preprocess_srt_splits_on_speaker_change():
    raw = PROJECT_SRT.read_text(encoding="utf-8")
    result = preprocess_transcript(raw, source_format=".srt")
    product_idx = next(
        i for i, utterance in enumerate(result.utterances) if utterance.speaker == "产品"
    )
    assert product_idx > 0
    assert result.utterances[product_idx - 1].speaker == "主持人"
    assert result.utterances[product_idx - 1].speaker != result.utterances[product_idx].speaker


def test_preprocess_denoise_removes_fillers():
    raw = """1
00:00:00,000 --> 00:00:05,000
后端：嗯，那个，就是说，进度没问题

2
00:00:05,500 --> 00:00:10,000
后端：这个模块已经完成
"""
    result = preprocess_transcript(raw, source_format=".srt")
    assert len(result.utterances) == 1
    assert result.utterances[0].speaker == "后端"
    assert "嗯" not in result.utterances[0].text
    assert "就是说" not in result.utterances[0].text
    assert "进度没问题" in result.utterances[0].text
    assert "这个模块已经完成" in result.utterances[0].text


def test_preprocess_txt_path():
    raw = TECH_REVIEW_TXT.read_text(encoding="utf-8")
    result = preprocess_transcript(raw, source_format=".txt")
    assert any(u.speaker == "张架构" for u in result.utterances)
    assert any(u.speaker == "孙后端" for u in result.utterances)
    assert any("WebSocket" in u.text for u in result.utterances)
    assert "00:00:" not in result.text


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


def test_preprocess_long_transcript_splits_chunks():
    marker = "后半段独特内容应在第二块中出现"
    pad = _pad_to_force_second_chunk("后端", marker)
    raw = _long_srt("主持人", pad, "后端", marker)
    result = preprocess_transcript(raw, source_format=".srt")
    assert len(result.chunks) > 1
    assert sum(len(chunk) for chunk in result.chunks) >= len(pad)
    assert marker in result.chunks[-1]
    assert all(len(chunk) <= MAX_CHARS + 200 for chunk in result.chunks)


def test_serialize_utterances_json():
    raw = """1
00:00:00,000 --> 00:00:05,000
后端：进度没问题
"""
    result = preprocess_transcript(raw, source_format=".srt")
    payload = json.loads(serialize_utterances_json(result.utterances))
    assert payload == [{"speaker": "后端", "text": "进度没问题"}]
