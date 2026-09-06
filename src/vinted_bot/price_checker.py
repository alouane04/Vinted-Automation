"""
Price Checker — best-effort search of Vinted for similar items
to provide competitive pricing data.

Falls back gracefully when Vinted blocks the request (anti-bot).
"""

import logging
from urllib.parse import quote

import requests

from .config import VINTED_BASE_URL

logger = logging.getLogger(__name__)


class VintedPriceChecker:
    """Search Vinted catalogue and return price statistics."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                ),
                "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
                "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.7",
            }
        )
        self._ready = False

    # ── session bootstrap ─────────────────────────────────

    def _init_session(self) -> None:
        """Visit Vinted homepage to obtain session cookies."""
        try:
            r = self.session.get(VINTED_BASE_URL, timeout=10, allow_redirects=True)
            self._ready = r.status_code == 200
            if self._ready:
                logger.info("Vinted session initialised")
            else:
                logger.warning("Vinted returned HTTP %s on init", r.status_code)
        except Exception as exc:
            logger.warning("Vinted session init failed: %s", exc)
            self._ready = False

    # ── public API ────────────────────────────────────────

    def search_prices(self, search_query: str) -> dict:
        """
        Return price statistics for items matching *search_query*.

        Always returns a dict.  Check ``result["found"]`` to know whether
        real market data is available.
        """
        if not search_query or not search_query.strip():
            return self._fallback("Pas de termes de recherche disponibles")

        if not self._ready:
            self._init_session()
        if not self._ready:
            return self._fallback("Connexion à Vinted impossible")

        try:
            self.session.headers["Accept"] = "application/json, text/plain, */*"
            r = self.session.get(
                f"{VINTED_BASE_URL}/api/v2/catalog/items",
                params={
                    "search_text": search_query.strip(),
                    "order": "relevance",
                    "per_page": "20",
                },
                timeout=10,
            )
            # Restore default accept
            self.session.headers["Accept"] = (
                "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
            )

            if r.status_code != 200:
                reason = {
                    401: "Session expirée",
                    403: "Bloqué par l'anti-bot Vinted",
                }.get(r.status_code, f"Erreur HTTP {r.status_code}")
                return self._fallback(reason)

            prices = self._extract_prices(r.json())
            if not prices:
                return self._fallback("Aucun prix exploitable trouvé")

            prices.sort()
            n = len(prices)
            search_url = f"{VINTED_BASE_URL}/catalog?search_text={quote(search_query.strip())}"

            return {
                "found": True,
                "count": n,
                "min": round(min(prices), 2),
                "max": round(max(prices), 2),
                "avg": round(sum(prices) / n, 2),
                "median": round(prices[n // 2], 2),
                "search_url": search_url,
            }

        except requests.Timeout:
            return self._fallback("Timeout lors de la recherche")
        except Exception as exc:
            logger.error("Price search error: %s", exc)
            return self._fallback(str(exc)[:120])

    # ── helpers ───────────────────────────────────────────

    @staticmethod
    def _extract_prices(data: dict) -> list[float]:
        """Pull numeric prices from the Vinted JSON response."""
        prices: list[float] = []
        for item in data.get("items", []):
            try:
                raw = item.get("price")
                if isinstance(raw, dict):
                    val = float(raw.get("amount", 0))
                elif isinstance(raw, (int, float)):
                    val = float(raw)
                elif isinstance(raw, str):
                    val = float(raw.replace(",", "."))
                else:
                    continue
                if val > 0:
                    prices.append(val)
            except (ValueError, TypeError):
                continue
        return prices

    @staticmethod
    def _fallback(reason: str) -> dict:
        return {
            "found": False,
            "reason": reason,
        }
