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

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
ASR_MODEL = os.getenv("ASR_MODEL", "whisper-1")
ASR_PROVIDER = os.getenv("ASR_PROVIDER", "openai")
UPLOAD_MAX_SIZE_MB = int(os.getenv("UPLOAD_MAX_SIZE_MB", "100"))
ASR_MAX_SIZE_MB = int(os.getenv("ASR_MAX_SIZE_MB", "25"))
INDUSTRY = os.getenv("INDUSTRY", "software_dev")

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a"}
DOC_EXTENSIONS = {".txt", ".srt"}
ALLOWED_EXTENSIONS = AUDIO_EXTENSIONS | DOC_EXTENSIONS

UPLOAD_MAX_BYTES = UPLOAD_MAX_SIZE_MB * 1024 * 1024
ASR_MAX_BYTES = ASR_MAX_SIZE_MB * 1024 * 1024
