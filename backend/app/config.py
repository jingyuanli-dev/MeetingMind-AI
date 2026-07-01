import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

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
