"""
Configuration module — loads environment variables from .env file.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# ── Telegram ──────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# ── Google Gemini AI ──────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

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
