"""
Price Checker — scrapes Vinted catalog HTML via HTTP/2 curl + cookie jar
to bypass Cloudflare 403 and compute real market statistics (p25, median, min, max, ♥).
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import threading
import time
import unicodedata
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from .config import VINTED_BASE_URL

logger = logging.getLogger(__name__)

NOISE_WORDS = (
    "pour piece",
    "pour pieces",
    "hs",
    "casse",
    "cassee",
    "boite vide",
    "carton vide",
    "notice",
    "manuel",
    "piece detachee",
    "pieces detachees",
    "telecommande seule",
    "cable seul",
    "chargeur seul",
)

ACCESSORY_NOISE_WORDS = (
    "cartouche",
    "cartouches",
    "toner",
    "ruban encre",
    "recharge encre",
    "sac aspirateur",
    "brosse aspirateur",
    "verre trempe",
    "film protecteur",
    "protecteur ecran",
    "coque",
    "etui",
    "couvercle seul",
)

ACCESSORY_HEAD_GROUPS: tuple[tuple[str, ...], ...] = (
    ("housse", "housses", "etui", "etuis", "gigbag"),
    ("sacoche", "sacoches", "pochette", "pochettes", "mallette", "mallettes"),
    ("sac", "sacs"),
    ("coque", "coques", "bumper"),
    ("bache", "baches"),
    ("support", "supports", "pied", "pieds", "trepied", "trepieds"),
    ("sangle", "sangles", "bandouliere"),
    ("couvercle", "couvercles"),
    ("cable", "cables", "cordon"),
    ("chargeur", "chargeurs", "adaptateur", "adaptateurs", "alimentation"),
    ("telecommande", "telecommandes"),
    ("batterie", "batteries"),
    ("verseuse", "carafe", "bol"),
)

_BUNDLE_PREFIX_RE = re.compile(
    r"(?:^|\W)(?:avec|et|plus|inclus|incluse|fourni|fournie|vendu\s+avec|vendue\s+avec|livre\s+avec|livree\s+avec)"
    r"(?:\s+(?:sa|son|ses|un|une|le|la|les|de|du|des|l'))?\s*$"
)
_BUNDLE_SUFFIX_RE = re.compile(r"^\s+(?:inclus|incluse|fourni|fournie)(?!\w)")


def _matching_head_groups(nquery: str) -> list[tuple[str, ...]]:
    return [
        group
        for group in ACCESSORY_HEAD_GROUPS
        if any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", nquery) for term in group)
    ]


def _title_matches_accessory_head(ntitle: str, groups: list[tuple[str, ...]]) -> bool:
    for group in groups:
        for term in group:
            for m in re.finditer(rf"(?<!\w){re.escape(term)}(?!\w)", ntitle):
                prefix = ntitle[: m.start()]
                suffix = ntitle[m.end() :]
                if "+" in prefix:
                    continue
                if _BUNDLE_PREFIX_RE.search(prefix):
                    continue
                if _BUNDLE_SUFFIX_RE.search(suffix):
                    continue
                return True
    return False


def _is_session_refresh_or_block(html_text: str) -> bool:
    if not html_text:
        return True
    head = html_text[:4000]
    if "<title>Session refresh</title>" in head or "Session refresh" in head[:1500]:
        return True
    return "Just a moment..." in head or "Enable JavaScript and cookies" in head


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    idx = (len(sorted_vals) - 1) * pct
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


class VintedPriceChecker:
    """Search Vinted catalogue HTML and return competitive pricing statistics."""

    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/141.0.0.0 Safari/537.36"
    )

    def __init__(
        self,
        timeout: int = 15,
        cache_ttl_sec: int = 900,
        cookie_file: str | None = None,
    ) -> None:
        self.timeout = timeout
        self.cache_ttl_sec = cache_ttl_sec
        self.cookie_max_age_sec = 1800
        self.cookie_file = cookie_file or os.path.join(
            tempfile.gettempdir(), "vinted_bot_cookies.txt"
        )
        self._curl_path = shutil.which("curl")
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, list[dict]]] = {}
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
            }
        )

    @staticmethod
    def build_search_url(query: str) -> str:
        return f"{VINTED_BASE_URL}/catalog?search_text={quote_plus(query.strip())}"

    def _fetch_html(self, url: str) -> tuple[int, str]:
        if self._curl_path:
            cmd = [
                self._curl_path,
                "-sS",
                "-L",
                "--max-time",
                str(self.timeout),
                "-b",
                self.cookie_file,
                "-c",
                self.cookie_file,
                "-w",
                "\n%{http_code}",
                url,
                "-H",
                f"User-Agent: {self.USER_AGENT}",
                "-H",
                "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "-H",
                "Accept-Language: fr-FR,fr;q=0.9,en;q=0.8",
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=self.timeout + 5,
                check=False,
            )
            if proc.returncode != 0:
                err_msg = proc.stderr.decode("utf-8", errors="ignore").strip()
                raise RuntimeError(f"curl error ({proc.returncode}): {err_msg or 'network error'}")
            raw = proc.stdout.decode("utf-8", errors="ignore")
            if "\n" not in raw:
                raise RuntimeError("Réponse vide de Vinted")
            html_text, code_str = raw.rsplit("\n", 1)
            return int(code_str.strip()), html_text

        resp = self.session.get(url, timeout=self.timeout)
        return resp.status_code, resp.text

    def _reset_cookies_if_stale(self, force: bool = False) -> None:
        if not self.cookie_file or not os.path.exists(self.cookie_file):
            return
        try:
            age = time.time() - os.path.getmtime(self.cookie_file)
            if force or age > self.cookie_max_age_sec:
                os.remove(self.cookie_file)
        except OSError:
            pass

    def _search_single_query(self, query: str, limit: int = 35) -> tuple[int, list[dict]]:
        cache_key = f"{_normalize(query)}:{limit}"
        now = time.time()
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached and (now - cached[0]) < self.cache_ttl_sec:
                return 200, cached[1]

            self._reset_cookies_if_stale(force=False)
            url = self.build_search_url(query)
            status_code, html_text = self._fetch_html(url)

            if status_code in (401, 403) or (
                status_code == 200 and _is_session_refresh_or_block(html_text)
            ):
                self._reset_cookies_if_stale(force=True)
                status_code, html_text = self._fetch_html(url)

            if status_code != 200:
                return status_code, []

            if _is_session_refresh_or_block(html_text):
                return 403, []

            parsed = self.parse_catalog_html(html_text, limit=limit)
            self._cache[cache_key] = (time.time(), parsed)
            return 200, parsed

    # ── public API ────────────────────────────────────────

    def search_prices(
        self,
        search_query: str | list[str] | None,
        min_matches: int = 2,
    ) -> dict:
        """
        Return price statistics for items matching *search_query* (or list of fallback queries).

        Always returns a dict. Check ``result["found"]`` to know whether real market data exists.
        """
        if isinstance(search_query, str):
            queries = [search_query.strip()] if search_query.strip() else []
        elif isinstance(search_query, list):
            queries = [str(q).strip() for q in search_query if q and str(q).strip()]
        else:
            queries = []

        if not queries:
            return self._fallback("Pas de termes de recherche disponibles")

        best: dict | None = None
        last_status = 0

        try:
            for query in queries:
                status_code, raw_items = self._search_single_query(query)
                last_status = status_code
                if status_code != 200:
                    continue

                nquery = _normalize(query)
                head_groups = _matching_head_groups(nquery)
                active_acc_terms = {term for group in head_groups for term in group}
                clean = [
                    it
                    for it in raw_items
                    if not any(noise in _normalize(it.get("title", "")) for noise in NOISE_WORDS)
                    and not any(
                        acc in _normalize(it.get("title", ""))
                        and acc not in nquery
                        and acc not in active_acc_terms
                        for acc in ACCESSORY_NOISE_WORDS
                    )
                    and (
                        not head_groups
                        or _title_matches_accessory_head(
                            _normalize(it.get("title", "")), head_groups
                        )
                    )
                ]
                if not clean and raw_items and not head_groups:
                    clean = raw_items

                prices = sorted(it["price_eur"] for it in clean if it.get("price_eur") is not None)
                if not prices:
                    continue

                favs = [it.get("favorites", 0) for it in clean]
                summary = {
                    "found": True,
                    "query_used": query,
                    "count": len(prices),
                    "min": round(min(prices), 2),
                    "max": round(max(prices), 2),
                    "p25": round(_percentile(prices, 0.25), 2),
                    "avg": round(sum(prices) / len(prices), 2),
                    "median": round(statistics.median(prices), 2),
                    "avg_favorites": round(sum(favs) / len(favs), 1) if favs else 0.0,
                    "search_url": self.build_search_url(query),
                }
                if best is None or summary["count"] > best["count"]:
                    best = summary
                if summary["count"] >= min_matches:
                    return summary

            if best is not None:
                return best

            if last_status and last_status != 200:
                reason = {
                    401: "Session expirée",
                    403: "Bloqué par l'anti-bot Vinted (HTTP 403)",
                }.get(last_status, f"Erreur HTTP {last_status}")
                return self._fallback(reason)

            return self._fallback("Aucun article similaire trouvé sur Vinted")

        except subprocess.TimeoutExpired:
            return self._fallback("Timeout lors de la recherche Vinted")
        except Exception as exc:
            logger.error("Price search error: %s", exc)
            return self._fallback(str(exc)[:120])

    # ── HTML + JSON parsers ───────────────────────────────

    @staticmethod
    def parse_catalog_html(html_text: str, limit: int = 35) -> list[dict]:
        """Parse Vinted catalog HTML grid items into title, price_eur, favorites, and URL."""
        soup = BeautifulSoup(html_text, "html.parser")
        cards = soup.select('[data-testid="grid-item"]')
        results: list[dict] = []

        for card in cards[:limit]:
            overlay = card.select_one('a[data-testid$="--overlay-link"]')
            if not overlay:
                continue

            href = overlay.get("href") or ""
            full_url = href if href.startswith("http") else f"{VINTED_BASE_URL}{href}"

            title_div = overlay.find("div", title=True)
            summary = (
                title_div["title"]
                if title_div and title_div.get("title")
                else " ".join(overlay.stripped_strings)
            )

            prices = re.findall(r"(\d[\d\s]*[.,]\d{2})\s*€", summary)
            seller_price: float | None = None
            if prices:
                try:
                    seller_price = float(prices[0].replace(" ", "").replace(",", "."))
                except ValueError:
                    seller_price = None

            if seller_price is None:
                m_price = re.search(r"(\d[\d\s]*[.,]\d{2})\s*€", " ".join(card.stripped_strings))
                if m_price:
                    try:
                        seller_price = float(m_price.group(1).replace(" ", "").replace(",", "."))
                    except ValueError:
                        seller_price = None

            if seller_price is None or seller_price <= 0:
                continue

            title = re.split(
                r",\s*(?:marque:|état:|etat:|\d)",
                summary,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip()

            favorites = 0
            fav_btn = card.select_one('button[data-testid$="--favourite"]')
            if fav_btn:
                aria = fav_btn.get("aria-label") or fav_btn.get_text(" ", strip=True)
                m_fav = re.search(r"(\d+)", aria)
                if m_fav:
                    favorites = int(m_fav.group(1))

            results.append(
                {
                    "title": title,
                    "price_eur": seller_price,
                    "favorites": favorites,
                    "url": full_url,
                }
            )

        return results

    @staticmethod
    def _extract_prices(data: dict) -> list[float]:
        """Pull numeric prices from legacy Vinted JSON payloads (kept for compatibility)."""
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
