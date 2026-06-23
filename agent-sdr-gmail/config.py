import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent

# ── Google Sheets ──────────────────────────────────────────────────────────────
SPREADSHEET_ID: str = os.getenv(
    "SPREADSHEET_ID",
    "1q8MJj494gE9EVtrhte1pfCYW_03tEOgANNchXoTRe5s",
)
GOOGLE_CREDENTIALS_FILE: str = os.getenv(
    "GOOGLE_CREDENTIALS_FILE",
    str(BASE_DIR / "credentials.json"),
)
SHEET_NAME: str = os.getenv("SHEET_NAME", "Sheet1")

GOOGLE_SCOPES: list[str] = [
    "https://www.googleapis.com/auth/spreadsheets",
]

# ── OpenAI ────────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ── Gmail ──────────────────────────────────────────────────────────────────────
GMAIL_SENDER: str = os.getenv("GMAIL_SENDER", "")
# OAuth 2.0 Client ID JSON (baixado do Google Cloud Console)
GMAIL_CREDENTIALS_FILE: str = os.getenv(
    "GMAIL_CREDENTIALS_FILE",
    str(BASE_DIR / "gmail_credentials.json"),
)
# Token persistido após o primeiro login — renovado automaticamente
GMAIL_TOKEN_FILE: str = os.getenv(
    "GMAIL_TOKEN_FILE",
    str(BASE_DIR / "gmail_token.json"),
)

# ── Delay entre envios (segundos) ──────────────────────────────────────────────
DELAY_MIN: int = int(os.getenv("DELAY_MIN", "30"))
DELAY_MAX: int = int(os.getenv("DELAY_MAX", "90"))

# ── Logging ────────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR: Path = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)


def setup_logging(name: str = "sdr") -> logging.Logger:
    log_file = LOG_DIR / "app.log"

    fmt = "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s"
    date_fmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
        format=fmt,
        datefmt=date_fmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )
    return logging.getLogger(name)
