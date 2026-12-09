"""Settings read once from the environment (.env), plus the business rules as named constants."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]  # the repository root

load_dotenv(BASE_DIR / ".env")

# ---------------------------------------------------------------- environment settings
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./seatdesk.db")
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
LLM_MODE = os.getenv("LLM_MODE", "mock")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ---------------------------------------------------------------- application settings
APP_TITLE = "SeatDesk"
APP_DESCRIPTION = "Secured seat-booking desk for intercity bus travel"
# The browser client served on port 5500. A hosted copy of the client (for example on
# Netlify) can be allowed through EXTRA_CORS_ORIGIN; it is empty by default, so a local
# run allows exactly http://localhost:5500.
EXTRA_CORS_ORIGIN = os.getenv("EXTRA_CORS_ORIGIN", "").strip().rstrip("/")
CORS_ORIGINS = ["http://localhost:5500"] + ([EXTRA_CORS_ORIGIN] if EXTRA_CORS_ORIGIN else [])
NOTIFICATIONS_LOG = BASE_DIR / "notifications.log"

# ---------------------------------------------------------------- business rules
ACTIVE_STATUSES = ("held", "confirmed", "boarded", "completed")  # statuses that occupy seats
CANCELLABLE_STATUSES = ("held", "confirmed")
ALLOWED_MOVES = {("confirmed", "boarded"), ("boarded", "completed")}  # PATCH /bookings/{id}/status
HOLD_MINUTES = 15  # a held booking older than this at the desk clock is stale
MAX_SEATS_PER_BOOKING = 6
DEFAULT_PAGE_LIMIT = 10
MAX_PAGE_LIMIT = 50
