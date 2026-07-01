import re
from pathlib import Path


def parse_transcript(path: Path) -> str:
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8-sig")
    if suffix == ".srt":
        return _parse_srt(raw)
    return raw.strip()


def _parse_srt(raw: str) -> str:
    lines = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or re.match(r"^\d+$", line):
            continue
        if re.match(r"\d{2}:\d{2}:\d{2}", line):
            continue
        lines.append(line)
    return "\n".join(lines)
