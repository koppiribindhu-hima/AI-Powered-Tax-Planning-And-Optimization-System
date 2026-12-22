"""Application configuration for Tax Saving Assistant."""

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration loaded from environment variables with safe defaults."""

    APP_NAME = "Tax Saving Assistant"
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DEBUG = os.environ.get("FLASK_DEBUG", "False").lower() == "true"

    INSTANCE_DIR = BASE_DIR / "instance"
    DATABASE_PATH = Path(
        os.environ.get("DATABASE_PATH") or (INSTANCE_DIR / "tax_assistant.db")
    )
    REPORTS_DIR = BASE_DIR / "generated_reports"

    # Session & cookie security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False").lower() == "true"
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB request cap

    # Financial Year defaults
    DEFAULT_FINANCIAL_YEAR = "2025-26"
    SUPPORTED_FINANCIAL_YEARS = ("2025-26", "2026-27")

    # Gemini AI configuration
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

    @classmethod
    def ensure_directories(cls) -> None:
        cls.INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
        cls.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
