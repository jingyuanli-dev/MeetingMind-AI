import re

_DUP_THRESHOLD = 0.85
_PUNCT_RE = re.compile(r"[，。！？、；：\"\"''（）()\[\]【】\s]+")


def normalize_text(text: str) -> str:
    return _PUNCT_RE.sub("", text.lower().strip())


def jaccard_similarity(left: str, right: str) -> float:
    left_chars = set(normalize_text(left))
    right_chars = set(normalize_text(right))
    if not left_chars and not right_chars:
        return 1.0
    if not left_chars or not right_chars:
        return 0.0
    overlap = len(left_chars & right_chars)
    union = len(left_chars | right_chars)
    return overlap / union


def is_duplicate_text(left: str, right: str, threshold: float = _DUP_THRESHOLD) -> bool:
    if normalize_text(left) == normalize_text(right):
        return True
    return jaccard_similarity(left, right) >= threshold
