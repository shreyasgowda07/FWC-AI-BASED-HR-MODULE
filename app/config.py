import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORE_FILE = DATA_DIR / "store.json"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "120"))

SECRET_KEY = os.getenv("FWC_SECRET_KEY", "fwc-dev-secret-change-in-production")
DEFAULT_SECRET_KEY = "fwc-dev-secret-change-in-production"

MAX_UPLOAD_BYTES = int(os.getenv("FWC_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
MIN_RESUME_BYTES = int(os.getenv("FWC_MIN_RESUME_BYTES", "20"))
ALLOWED_UPLOAD_EXTENSIONS = {".txt", ".pdf", ".docx"}

VALID_CANDIDATE_STATUSES = frozenset(
    {"Screened", "Shortlisted", "Interviewed", "Hired", "Rejected"}
)

DEFAULT_APP_CONFIG = {
    "min_match_score": 50,
    "shortlist_score": 75,
    "interview_prep_seconds": 2,
}
