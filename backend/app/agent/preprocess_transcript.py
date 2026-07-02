import json
import logging
import re
from dataclasses import dataclass

from app.services.logger import log_agent_node
from app.config import get_chunk_max_chars
from app.models.task import ProgressCallback

logger = logging.getLogger(__name__)

MAX_CHARS = get_chunk_max_chars()

FILLER_WORDS: frozenset[str] = frozenset(
    {
        "嗯",
        "啊",
        "额",
        "这个",
        "那个",
        "就是说",
        "然后",
        "所以嘛",
        "对吧",
        "对不对",
        "懂吧",
        "你懂我意思吧",
        "这样子",
        "那个啥",
    }
)

CLAUSE_SPLIT_RE = re.compile(r"[，。！？、；：]")
SPEAKER_RE = re.compile(
    r"^\[([^\]]+)\]:\s*(.*)$|^(?P<name>[^：:\n]+)[：:]\s*(?P<body>.*)$"
)
SRT_INDEX_RE = re.compile(r"^\d+$")
SRT_TIMECODE_RE = re.compile(r"\d{2}:\d{2}:\d{2}")


@dataclass
class Utterance:
    speaker: str | None
    text: str


@dataclass
class SrtCue:
    index: int
    text: str


@dataclass
class PreprocessedTranscript:
    utterances: list[Utterance]
    text: str
    speakers: list[str]
    chunks: list[str]


def normalize_raw(raw: str) -> str:
    text = raw.replace("\ufeff", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(r"\-\-\>", "-->").replace(r"\-\>", "-->")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def parse_speaker_line(line: str) -> tuple[str | None, str]:
    match = SPEAKER_RE.match(line.strip())
    if not match:
        return None, line.strip()
    if match.group(1) is not None:
        return match.group(1).strip(), match.group(2).strip()
    return match.group("name").strip(), match.group("body").strip()


def _is_srt_timecode_line(line: str) -> bool:
    return "-->" in line or SRT_TIMECODE_RE.search(line) is not None


def parse_srt_cues(raw: str) -> list[SrtCue]:
    cues: list[SrtCue] = []
    lines = raw.splitlines()
    cue_index = 0
    index = 0

    while index < len(lines):
        while index < len(lines) and not lines[index].strip():
            index += 1
        if index >= len(lines):
            break

        if SRT_INDEX_RE.match(lines[index].strip()):
            index += 1
            while index < len(lines) and not lines[index].strip():
                index += 1

        if index >= len(lines):
            break

        timecode_line = lines[index].strip()
        if not _is_srt_timecode_line(timecode_line):
            index += 1
            continue

        index += 1
        while index < len(lines) and not lines[index].strip():
            index += 1

        text_lines: list[str] = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(lines[index].strip())
            index += 1

        if not text_lines:
            logger.warning("Skipping invalid SRT block: empty text")
            continue

        cue_index += 1
        cues.append(SrtCue(index=cue_index, text="\n".join(text_lines)))

    return cues


def parse_txt_lines(raw: str) -> list[SrtCue]:
    cues: list[SrtCue] = []
    for index, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if stripped:
            cues.append(SrtCue(index=index, text=stripped))
    return cues


def merge_to_utterances(cues: list[SrtCue]) -> list[Utterance]:
    utterances: list[Utterance] = []

    for cue in cues:
        speaker, body = parse_speaker_line(cue.text)
        if speaker is None:
            if utterances:
                utterances[-1].text += body
            else:
                utterances.append(Utterance(speaker=None, text=body))
            continue

        if utterances and utterances[-1].speaker == speaker:
            utterances[-1].text += body
        else:
            utterances.append(Utterance(speaker=speaker, text=body))

    return utterances


def _strip_boundary_fillers(clause: str) -> str:
    clause = clause.strip()
    if not clause:
        return ""

    sorted_fillers = sorted(FILLER_WORDS, key=len, reverse=True)
    changed = True
    while changed:
        changed = False
        for filler in sorted_fillers:
            if not clause.startswith(filler):
                continue
            remainder = clause[len(filler) :].lstrip("，、 ")
            if filler in ("这个", "那个") and _has_meaningful_content(remainder):
                continue
            clause = remainder
            changed = True
            break

    changed = True
    while changed:
        changed = False
        for filler in sorted_fillers:
            if not clause.endswith(filler):
                continue
            remainder = clause[: -len(filler)].rstrip("，、 ")
            if filler in ("这个", "那个") and _has_meaningful_content(remainder):
                continue
            clause = remainder
            changed = True
            break

    return clause.strip()


def _has_meaningful_content(text: str) -> bool:
    text = text.strip()
    if not text:
        return False
    remaining = text
    sorted_fillers = sorted(FILLER_WORDS, key=len, reverse=True)
    changed = True
    while changed:
        changed = False
        for filler in sorted_fillers:
            if remaining.startswith(filler):
                remaining = remaining[len(filler) :].lstrip("，、 ")
                changed = True
                break
    return bool(remaining.strip())


def denoise_utterances(utterances: list[Utterance]) -> list[Utterance]:
    denoised: list[Utterance] = []
    for utterance in utterances:
        clauses = CLAUSE_SPLIT_RE.split(utterance.text)
        cleaned_clauses: list[str] = []
        for clause in clauses:
            cleaned = _strip_boundary_fillers(clause)
            if cleaned:
                cleaned_clauses.append(cleaned)
        text = "，".join(cleaned_clauses)
        if text:
            denoised.append(Utterance(speaker=utterance.speaker, text=text))
    return denoised


def format_utterances_to_text(utterances: list[Utterance]) -> str:
    lines: list[str] = []
    for utterance in utterances:
        if utterance.speaker:
            lines.append(f"{utterance.speaker}：{utterance.text}")
        else:
            lines.append(utterance.text)
    return "\n".join(lines)


def collect_speakers(utterances: list[Utterance]) -> list[str]:
    speakers: list[str] = []
    for utterance in utterances:
        if utterance.speaker and utterance.speaker not in speakers:
            speakers.append(utterance.speaker)
    return speakers


def split_utterance_chunks(utterances: list[Utterance]) -> list[str]:
    if not utterances:
        return [""]

    chunks: list[str] = []
    current_lines: list[str] = []
    current_len = 0

    for utterance in utterances:
        line = (
            f"{utterance.speaker}：{utterance.text}"
            if utterance.speaker
            else utterance.text
        )
        line_len = len(line) + (1 if current_lines else 0)

        if current_lines and current_len + line_len > MAX_CHARS:
            chunks.append("\n".join(current_lines))
            current_lines = [line]
            current_len = len(line)
        else:
            current_lines.append(line)
            current_len += line_len

        if len(line) > MAX_CHARS:
            logger.warning(
                "Single utterance exceeds MAX_CHARS=%d; keeping intact", MAX_CHARS
            )

    if current_lines:
        chunks.append("\n".join(current_lines))

    return chunks or [""]


def serialize_utterances_json(utterances: list[Utterance]) -> str:
    payload = [
        {"speaker": utterance.speaker, "text": utterance.text}
        for utterance in utterances
    ]
    return json.dumps(payload, ensure_ascii=False)


def preprocess_transcript(
    transcript: str,
    on_progress: ProgressCallback | None = None,
    *,
    source_format: str | None = None,
) -> PreprocessedTranscript:
    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 5})

    log_agent_node(
        "preprocess_transcript",
        "start",
        {"source_format": source_format, "input_len": len(transcript)},
    )

    normalized = normalize_raw(transcript)
    if source_format == ".srt":
        cues = parse_srt_cues(normalized)
    else:
        cues = parse_txt_lines(normalized)

    utterances = merge_to_utterances(cues)

    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 10})

    utterances = denoise_utterances(utterances)
    text = format_utterances_to_text(utterances)
    speakers = collect_speakers(utterances)
    chunks = split_utterance_chunks(utterances)

    if on_progress:
        on_progress("stage", {"name": "preprocessing", "progress": 15})

    log_agent_node(
        "preprocess_transcript",
        "complete",
        {
            "utterances": len(utterances),
            "speakers": speakers,
            "chunks": len(chunks),
            "text_len": len(text),
        },
    )

    return PreprocessedTranscript(
        utterances=utterances,
        text=text,
        speakers=speakers,
        chunks=chunks,
    )
