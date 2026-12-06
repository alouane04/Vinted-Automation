"""
Configuration module — loads environment variables from .env file.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_ENV_PATH if _ENV_PATH.exists() else None)

# ── Telegram ──────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# ── Google Gemini AI ──────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv(
        "GEMINI_FALLBACK_MODELS",
        "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-4-hydrogen",
    ).split(",")
    if m.strip()
]

# ── Vinted ────────────────────────────────────────────────
VINTED_COUNTRY = os.getenv("VINTED_COUNTRY", "fr")
VINTED_BASE_URL = f"https://www.vinted.{VINTED_COUNTRY}"


def validate_config() -> None:
    """Raise if any required env var is missing."""
    missing = []
    if not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if missing:
        raise ValueError(
            f"❌ Variables d'environnement manquantes: {', '.join(missing)}\n"
            "Copiez .env.example vers .env et remplissez vos clés API."
        )
