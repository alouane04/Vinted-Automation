#!/usr/bin/env python3
"""
Vinted Auto-Listing Bot
━━━━━━━━━━━━━━━━━━━━━━
Send item photos via Telegram → get a ready-to-paste Vinted listing.
"""

from __future__ import annotations

import contextlib
import html
import logging
import threading
import time
from collections import defaultdict

import telebot
from telebot import apihelper

from .ai_engine import VintedAIEngine
from .config import TELEGRAM_BOT_TOKEN, validate_config
from .formatter import ListingFormatter
from .price_checker import VintedPriceChecker

# ── Telegram HTTP timeouts ────────────────────────────────
apihelper.CONNECT_TIMEOUT = 15
apihelper.READ_TIMEOUT = 30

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

    @bot.message_handler(commands=["start", "help"])
    def cmd_start(message: telebot.types.Message) -> None:
        bot.send_message(message.chat.id, fmt.format_welcome(), parse_mode="HTML")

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
            "📸 Envoyez-moi une <b>photo</b> (ou plusieurs d'un coup) pour générer une annonce Vinted !\n\n"
            "💡 Vous pouvez ajouter une légende avec la photo "
            "(ex: <i>marque, taille/diamètre, état</i>)",
            parse_mode="HTML",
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


def _with_retry(fn, *args, retries: int = 3, delay: float = 1.5, **kwargs):
    """Retry transient Telegram API/network timeouts before giving up."""
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                logger.warning("Telegram call retry %d/%d: %s", attempt, retries, exc)
                time.sleep(delay * attempt)
    raise last_err  # type: ignore[misc]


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
    status = None
    try:
        status = _with_retry(
            bot.send_message,
            chat_id,
            fmt.format_processing(photo_count),
            parse_mode="HTML",
            retries=2,
        )
    except Exception as exc:
        logger.warning("Could not send processing indicator: %s", exc)

    try:
        # 1. Download all photos (highest resolution available)
        images: list[bytes] = []
        user_hint: str | None = None

        for msg in messages:
            fid = msg.photo[-1].file_id
            info = _with_retry(bot.get_file, fid)
            images.append(_with_retry(bot.download_file, info.file_path))
            if user_hint is None and msg.caption:
                user_hint = msg.caption

        logger.info("Downloaded %d photo(s), hint=%s", len(images), user_hint)

        # 2. AI analysis
        listing = ai.analyze_item(images, user_hint)
        logger.info(
            "AI listing generated (%s): %s",
            listing.get("_model_used", "?"),
            listing.get("titre", "?"),
        )

        # 3. Price comparison (best-effort across primary + alternative queries)
        queries = [
            listing.get("recherche_vinted", ""),
            listing.get("recherche_alternative", ""),
            f"{listing.get('marque', '')} {listing.get('titre', '')}".strip(),
        ]
        price_data = price_checker.search_prices([q for q in queries if q and q.strip()])

        # 4. Format & send
        result = fmt.format_listing(listing, price_data)

        if status is not None:
            with contextlib.suppress(Exception):
                bot.delete_message(chat_id, status.message_id)

        _send_long(bot, chat_id, result)

    except Exception as exc:
        logger.error("Processing failed: %s", exc, exc_info=True)
        err_text = fmt.format_error(str(exc))
        if status is not None:
            try:
                _with_retry(
                    bot.edit_message_text,
                    err_text,
                    chat_id,
                    status.message_id,
                    parse_mode="HTML",
                    retries=2,
                )
                return
            except Exception:
                pass
        with contextlib.suppress(Exception):
            _with_retry(bot.send_message, chat_id, err_text, parse_mode="HTML", retries=2)


def _send_long(bot: telebot.TeleBot, chat_id: int, text: str, limit: int = 4096) -> None:
    """Send an HTML message, splitting cleanly if it exceeds Telegram's limit."""
    if len(text) <= limit:
        _with_retry(
            bot.send_message,
            chat_id,
            text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        return

    chunks: list[str] = []
    buf = ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > limit:
            chunks.append(buf)
            buf = line
        else:
            buf += ("\n" if buf else "") + line
    if buf:
        chunks.append(buf)

    for idx, chunk in enumerate(chunks):
        try:
            _with_retry(
                bot.send_message,
                chat_id,
                chunk,
                parse_mode="HTML",
                disable_web_page_preview=True,
                retries=2,
            )
        except Exception:
            # Fallback plain text if a <pre> block got split mid-tag
            _with_retry(
                bot.send_message,
                chat_id,
                html.unescape(chunk),
                disable_web_page_preview=True,
                retries=2,
            )
        if idx < len(chunks) - 1:
            time.sleep(0.3)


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
