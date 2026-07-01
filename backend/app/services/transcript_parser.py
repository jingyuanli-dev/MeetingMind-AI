from pathlib import Path


def parse_transcript(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig").strip()
