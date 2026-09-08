#!/usr/bin/env python3
"""
Vinted Auto-Listing Bot
━━━━━━━━━━━━━━━━━━━━━━
Send clothing photos via Telegram → get a ready-to-paste Vinted listing.

Features
--------
• Single or multi-photo analysis (send several at once)
• AI-powered listing generation (Google Gemini Vision)
• Market price comparison on Vinted
• Copy-pasteable fields formatted for mobile
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections import defaultdict

import telebot

from .ai_engine import VintedAIEngine
from .config import TELEGRAM_BOT_TOKEN, validate_config
from .formatter import ListingFormatter
from .price_checker import VintedPriceChecker

# ── logging ───────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-18s  %(levelname)-7s  %(message)s",
)
logger = logging.getLogger("vinted_bot")

# ── multi-photo buffer ────────────────────────────────────
#  Telegram sends each photo in a media-group as a separate update.
#  We buffer them for a few seconds, then process the group together.
_group_buf: dict[str, list] = defaultdict(list)
_group_timers: dict[str, threading.Timer] = {}
_GROUP_WAIT = 3.0  # seconds to wait for the full group


def _create_bot() -> telebot.TeleBot:
    """Create and configure the Telegram bot instance."""
    validate_config()

    bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)
    ai = VintedAIEngine()
    price_checker = VintedPriceChecker()
    fmt = ListingFormatter()

    # ══════════════════════════════════════════════════════
    #  Handlers
    # ══════════════════════════════════════════════════════

    @bot.message_handler(commands=["start", "help"])
    def cmd_start(message: telebot.types.Message) -> None:
        bot.send_message(message.chat.id, fmt.format_welcome(), parse_mode="Markdown")

    @bot.message_handler(content_types=["photo"])
    def on_photo(message: telebot.types.Message) -> None:
        """Route incoming photos: buffer groups, process singles immediately."""
        gid = message.media_group_id

        if gid:
            _group_buf[gid].append(message)
            if gid in _group_timers:
                _group_timers[gid].cancel()
            t = threading.Timer(
                _GROUP_WAIT,
                _process_group,
                args=[bot, ai, price_checker, fmt, gid, message.chat.id],
            )
            _group_timers[gid] = t
            t.start()
        else:
            _process_photos(bot, ai, price_checker, fmt, [message], message.chat.id)

    @bot.message_handler(func=lambda m: True)
    def on_text(message: telebot.types.Message) -> None:
        bot.reply_to(
            message,
            "📸 Envoyez-moi une *photo* d'un article pour générer une annonce Vinted !\n\n"
            "💡 Vous pouvez ajouter un commentaire avec la photo "
            "(ex: _marque, taille, état_)",
            parse_mode="Markdown",
        )

    return bot


# ══════════════════════════════════════════════════════════
#  Processing pipeline
# ══════════════════════════════════════════════════════════


def _process_group(
    bot: telebot.TeleBot,
    ai: VintedAIEngine,
    price_checker: VintedPriceChecker,
    fmt: ListingFormatter,
    group_id: str,
    chat_id: int,
) -> None:
    """Called by the timer once we've collected every photo in the group."""
    messages = _group_buf.pop(group_id, [])
    _group_timers.pop(group_id, None)
    if messages:
        _process_photos(bot, ai, price_checker, fmt, messages, chat_id)


def _process_photos(
    bot: telebot.TeleBot,
    ai: VintedAIEngine,
    price_checker: VintedPriceChecker,
    fmt: ListingFormatter,
    messages: list,
    chat_id: int,
) -> None:
    """Download photos → AI analysis → price check → send listing."""
    photo_count = len(messages)

    status = bot.send_message(chat_id, fmt.format_processing(photo_count), parse_mode="Markdown")

    try:
        # 1. Download all photos (highest resolution available)
        images: list[bytes] = []
        user_hint: str | None = None

        for msg in messages:
            fid = msg.photo[-1].file_id
            info = bot.get_file(fid)
            images.append(bot.download_file(info.file_path))
            if user_hint is None and msg.caption:
                user_hint = msg.caption

        logger.info("Downloaded %d photo(s), hint=%s", len(images), user_hint)

        # 2. AI analysis
        listing = ai.analyze_item(images, user_hint)
        logger.info("AI listing generated: %s", listing.get("titre", "?"))

        # 3. Price comparison (best-effort)
        search_q = listing.get("recherche_vinted", "")
        if not search_q:
            brand = listing.get("marque", "")
            titre = listing.get("titre", "")
            search_q = f"{brand} {titre}".strip()

        price_data = price_checker.search_prices(search_q)

        # 4. Format & send
        result = fmt.format_listing(listing, price_data)

        with contextlib.suppress(Exception):
            bot.delete_message(chat_id, status.message_id)

        _send_long(bot, chat_id, result)

    except Exception as exc:
        logger.error("Processing failed: %s", exc, exc_info=True)
        try:
            bot.edit_message_text(
                fmt.format_error(str(exc)),
                chat_id,
                status.message_id,
                parse_mode="Markdown",
            )
        except Exception:
            bot.send_message(chat_id, fmt.format_error(str(exc)), parse_mode="Markdown")


def _send_long(bot: telebot.TeleBot, chat_id: int, text: str, limit: int = 4096) -> None:
    """Send a message, splitting at newlines if it exceeds Telegram's limit."""
    if len(text) <= limit:
        bot.send_message(chat_id, text, parse_mode="Markdown", disable_web_page_preview=True)
        return

    buf = ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > limit:
            bot.send_message(chat_id, buf, parse_mode="Markdown", disable_web_page_preview=True)
            time.sleep(0.3)
            buf = line
        else:
            buf += ("\n" if buf else "") + line
    if buf:
        bot.send_message(chat_id, buf, parse_mode="Markdown", disable_web_page_preview=True)


# ══════════════════════════════════════════════════════════
#  Entry point
# ══════════════════════════════════════════════════════════


def main() -> None:
    """Start the bot (blocking)."""
    bot = _create_bot()
    logger.info("🚀  Vinted Auto-Listing Bot démarré !")
    logger.info("En attente de photos…")
    bot.infinity_polling(timeout=60, long_polling_timeout=60)


if __name__ == "__main__":
    main()
