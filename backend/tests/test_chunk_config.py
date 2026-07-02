from app.config import get_chunk_max_chars


def test_get_chunk_max_chars_explicit_override(monkeypatch):
    monkeypatch.setenv("CHUNK_MAX_CHARS", "12000")
    assert get_chunk_max_chars() == 12000


def test_get_chunk_max_chars_derived_from_context_window(monkeypatch):
    monkeypatch.delenv("CHUNK_MAX_CHARS", raising=False)
    monkeypatch.setenv("LLM_CONTEXT_WINDOW", "32000")
    monkeypatch.setenv("CHUNK_SYSTEM_TOKEN_RESERVE", "6000")
    monkeypatch.setenv("CHUNK_OUTPUT_TOKEN_RESERVE", "4096")
    monkeypatch.setenv("CHUNK_SAFETY_RATIO", "0.85")
    monkeypatch.setenv("CHUNK_CHARS_PER_TOKEN", "0.75")
    monkeypatch.setenv("CHUNK_MAX_CHARS_CAP", "48000")
    assert get_chunk_max_chars() == 13963


def test_get_chunk_max_chars_respects_cap(monkeypatch):
    monkeypatch.delenv("CHUNK_MAX_CHARS", raising=False)
    monkeypatch.setenv("LLM_CONTEXT_WINDOW", "128000")
    monkeypatch.setenv("CHUNK_MAX_CHARS_CAP", "48000")
    assert get_chunk_max_chars() == 48000
