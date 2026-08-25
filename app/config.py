import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if present
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR}/revpilot.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MAX_RECOVERY_ATTEMPTS = int(os.getenv("MAX_RECOVERY_ATTEMPTS", "3"))
MIN_RECOVERY_SCORE_THRESHOLD = int(os.getenv("MIN_RECOVERY_SCORE_THRESHOLD", "25"))
PROJECT_NAME = "RevPilot — AI Revenue Recovery Agent"
API_V1_STR = "/api"
