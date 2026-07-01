import logging
import re
from dataclasses import dataclass

from app.models.task import ProgressCallback

logger = logging.getLogger(__name__)
MAX_CHARS = 12000


@dataclass
class PreprocessedTranscript:
    text: str
    speakers: list[str]
    chunks: list[str]


def preprocess_transcript(
    transcript: str,
    on_progress: ProgressCallback | None = None,
) -> PreprocessedTranscript:
    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 5})

    text = transcript.replace("\ufeff", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    speakers: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^\[([^\]]+)\]:", line) or re.match(r"^([^：:]+)[：:]", line)
        if m:
            name = m.group(1).strip()
            if name and name not in speakers:
                speakers.append(name)

    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 10})

    chunks = _split_chunks(text)
    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 15})

    return PreprocessedTranscript(text=text, speakers=speakers, chunks=chunks)


def _split_chunks(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    logger.warning("ChunkSummarizer stub: truncating transcript to %d chars", MAX_CHARS)
    return [text[:MAX_CHARS]]
