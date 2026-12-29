"""Reads settings from .env (on my PC) or environment variables (online)."""
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv(encoding="utf-8-sig")

AI_BASE_URL = os.getenv("AI_BASE_URL", "").strip()
AI_SERVICE = urlparse(AI_BASE_URL).hostname or "not set"  # shown to the user
AI_MODEL = os.getenv("AI_MODEL", "").strip()
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_THINKING = os.getenv("AI_THINKING", "off").strip().lower()

AI_TIMEOUT_SECONDS = 130   # per call, so two calls fit in Vercel's 300 seconds
AI_MAX_TOKENS = 4500       # longest reply; raise it if AI_THINKING is on
MIN_INPUT_CHARS = 200      # too little text can't give 5 fair questions
MAX_INPUT_CHARS = 60_000   # longest study material per note
MAX_PDF_BYTES = 4 * 1024 * 1024
MAX_PDF_PAGES = 30
MAX_REQUEST_BYTES = 4_500_000  # Vercel refuses anything bigger

ON_VERCEL = bool(os.getenv("VERCEL"))  # Vercel sets this by itself
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()  # signs the login cookie
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing. See .env.example.")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if ON_VERCEL and not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Files on Vercel are not kept, so SQLite can't be used.")
if not DATABASE_URL:
    DATABASE_URL = f"sqlite:///{Path(__file__).with_name('pas_ai_notes.db').as_posix()}"
# Neon gives postgres:// or postgresql://. SQLAlchemy also needs the driver's name.
DATABASE_URL = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", DATABASE_URL)
