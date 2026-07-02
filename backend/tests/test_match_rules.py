from pathlib import Path

from app.agent.classify_scene import RULE_CONFIDENCE, _match_rules

ROOT = Path(__file__).resolve().parents[2]
MOCK_DIR = ROOT / "data" / "mock_transcripts"


def test_tech_review_priority_over_progress():
    result = _match_rules("今天评审各阶段进度")
    assert result is not None
    assert result.scene_id == "tech_review"
    assert result.confidence == RULE_CONFIDENCE
    assert result.source == "rule"


def test_progress_sync_when_only_progress_keywords():
    result = _match_rules("站会同步 sprint 进度，有一个阻塞")
    assert result is not None
    assert result.scene_id == "progress_sync"


def test_progress_sync_wins_over_general_tech_keywords():
    result = _match_rules("站会讨论新方案")
    assert result is not None
    assert result.scene_id == "progress_sync"


def test_tech_review_from_general_keywords_only():
    result = _match_rules("讨论架构方案和备选方案")
    assert result is not None
    assert result.scene_id == "tech_review"


def test_no_match_returns_none():
    assert _match_rules("今天天气不错，大家随便聊聊") is None


def test_mock_transcripts():
    tech = (MOCK_DIR / "tech_review.txt").read_text(encoding="utf-8")
    progress = (MOCK_DIR / "progress_sync.txt").read_text(encoding="utf-8")
    assert _match_rules(tech).scene_id == "tech_review"
    assert _match_rules(progress).scene_id == "progress_sync"
