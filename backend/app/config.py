import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

DATA_DIR = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
MOCK_TRANSCRIPTS_DIR = DATA_DIR / "mock_transcripts"

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

LOG_DIR = Path(os.getenv("LOG_DIR", str(PROJECT_ROOT / "log")))
LOG_DIR.mkdir(parents=True, exist_ok=True)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL", "gpt-4o")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", OPENROUTER_API_KEY)
LLM_MODEL = OPENAI_MODEL
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")
UPLOAD_MAX_SIZE_MB = int(os.getenv("UPLOAD_MAX_SIZE_MB", "100"))
INDUSTRY = os.getenv("INDUSTRY", "software_dev")
MAX_VALIDATION_RETRIES = int(os.getenv("MAX_VALIDATION_RETRIES", "2"))
ENABLE_LLM_SEMANTIC_VALIDATION = (
    os.getenv("ENABLE_LLM_SEMANTIC_VALIDATION", "false").lower() == "true"
)

def get_chunk_max_chars() -> int:
    explicit = os.getenv("CHUNK_MAX_CHARS")
    if explicit:
        return max(4000, int(explicit))
    context_window = int(os.getenv("LLM_CONTEXT_WINDOW", "32000"))
    system_reserve = int(os.getenv("CHUNK_SYSTEM_TOKEN_RESERVE", "6000"))
    output_reserve = int(os.getenv("CHUNK_OUTPUT_TOKEN_RESERVE", "4096"))
    safety_ratio = float(os.getenv("CHUNK_SAFETY_RATIO", "0.85"))
    chars_per_token = float(os.getenv("CHUNK_CHARS_PER_TOKEN", "0.75"))
    max_cap = int(os.getenv("CHUNK_MAX_CHARS_CAP", "48000"))
    token_budget = (context_window - system_reserve - output_reserve) * safety_ratio
    char_budget = int(token_budget * chars_per_token)
    return max(4000, min(char_budget, max_cap))


DOC_EXTENSIONS = {".txt", ".srt"}
ALLOWED_EXTENSIONS = DOC_EXTENSIONS

UPLOAD_MAX_BYTES = UPLOAD_MAX_SIZE_MB * 1024 * 1024
