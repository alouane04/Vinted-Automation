"""Tests for the VintedPriceChecker (price extraction / fallback logic)."""

from unittest.mock import patch

from vinted_bot.price_checker import VintedPriceChecker

# ── _extract_prices ───────────────────────────────────────


class TestExtractPrices:
    """Test price extraction from various Vinted API response formats."""

    def test_dict_price_with_amount(self):
        data = {
            "items": [
                {"price": {"amount": "15.50"}},
                {"price": {"amount": "22.00"}},
            ]
        }
        prices = VintedPriceChecker._extract_prices(data)
        assert prices == [15.5, 22.0]

    def test_numeric_price(self):
        data = {"items": [{"price": 10.0}, {"price": 20}]}
        prices = VintedPriceChecker._extract_prices(data)
        assert prices == [10.0, 20.0]

    def test_string_price(self):
        data = {"items": [{"price": "12,50"}, {"price": "8.00"}]}
        prices = VintedPriceChecker._extract_prices(data)
        assert prices == [12.5, 8.0]

    def test_zero_prices_filtered(self):
        data = {"items": [{"price": 0}, {"price": {"amount": 0}}, {"price": 10}]}
        prices = VintedPriceChecker._extract_prices(data)
        assert prices == [10.0]

    def test_empty_items(self):
        assert VintedPriceChecker._extract_prices({"items": []}) == []

    def test_no_items_key(self):
        assert VintedPriceChecker._extract_prices({}) == []

    def test_invalid_price_skipped(self):
        data = {"items": [{"price": None}, {"price": "abc"}, {"price": 5}]}
        prices = VintedPriceChecker._extract_prices(data)
        assert prices == [5.0]

    def test_mixed_formats(self):
        data = {
            "items": [
                {"price": {"amount": 10}},
                {"price": 20.5},
                {"price": "30,00"},
            ]
        }
        prices = VintedPriceChecker._extract_prices(data)
        assert len(prices) == 3


# ── _fallback ─────────────────────────────────────────────


class TestFallback:
    def test_returns_not_found(self):
        result = VintedPriceChecker._fallback("some reason")
        assert result["found"] is False
        assert result["reason"] == "some reason"


# ── search_prices (edge cases, no network) ────────────────


class TestSearchPricesEdgeCases:
    def test_empty_query_returns_fallback(self):
        checker = VintedPriceChecker()
        result = checker.search_prices("")
        assert result["found"] is False

    def test_whitespace_query_returns_fallback(self):
        checker = VintedPriceChecker()
        result = checker.search_prices("   ")
        assert result["found"] is False

    def test_none_query_returns_fallback(self):
        checker = VintedPriceChecker()
        # noinspection PyTypeChecker
        result = checker.search_prices(None)
        assert result["found"] is False


SAMPLE_HTML = """
<div data-testid="grid-item">
  <a data-testid="i1--overlay-link" href="/items/101-faitout">
    <div title="Faitout inox Tefal 24cm, marque: Tefal, état: Très bon état, 12.00 €, 13.30 €"></div>
  </a>
  <button data-testid="i1--favourite" aria-label="11 favoris">11</button>
</div>
<div data-testid="grid-item">
  <a data-testid="i2--overlay-link" href="/items/102-cocotte">
    <div title="Cocotte fonte, marque: Staub, état: Bon état, 20.00 €, 21.70 €"></div>
  </a>
  <button data-testid="i2--favourite" aria-label="5 favoris">5</button>
</div>
<div data-testid="grid-item">
  <a data-testid="i3--overlay-link" href="/items/103-casserole-hs">
    <div title="Casserole pour pieces hs, marque: Tefal, état: Satisfaisant, 2.00 €, 3.00 €"></div>
  </a>
</div>
"""


class TestHtmlParsingAndCurl:
    def test_parse_catalog_html_extracts_items_and_favorites(self):
        items = VintedPriceChecker.parse_catalog_html(SAMPLE_HTML)
        assert len(items) == 3
        assert items[0]["price_eur"] == 12.0
        assert items[0]["favorites"] == 11
        assert items[1]["price_eur"] == 20.0

    def test_search_prices_filters_noise_and_computes_stats(self):
        checker = VintedPriceChecker()
        with patch.object(checker, "_fetch_html", return_value=(200, SAMPLE_HTML)) as mock_fetch:
            res = checker.search_prices(["faitout tefal", "faitout"], min_matches=2)
            assert res["found"] is True
            assert res["count"] == 2
            assert res["min"] == 12.0
            assert res["max"] == 20.0
            assert res["median"] == 16.0
            assert res["avg_favorites"] == 8.0
            assert mock_fetch.call_count == 1
            # Second call hits cache
            res2 = checker.search_prices("faitout tefal", min_matches=2)
            assert res2["median"] == 16.0
            assert mock_fetch.call_count == 1

    def test_session_refresh_resets_cookie_jar_and_retries(self, tmp_path):
        cookie_path = tmp_path / "cookies.txt"
        cookie_path.write_text("expired")
        checker = VintedPriceChecker(cookie_file=str(cookie_path))
        refresh_html = "<html><head><title>Session refresh</title></head></html>"
        with patch.object(
            checker,
            "_fetch_html",
            side_effect=[(200, refresh_html), (200, SAMPLE_HTML)],
        ) as mock_fetch:
            res = checker.search_prices(["faitout tefal"], min_matches=2)
        assert mock_fetch.call_count == 2
        assert not cookie_path.exists()
        assert res["found"] is True
        assert res["median"] == 16.0

    def test_accessory_query_excludes_main_items_and_bundles(self):
        bag_html = """
        <div data-testid="grid-item">
          <a data-testid="i1--overlay-link" href="/items/1-housse">
            <div title="Housse de guitare 3/4, marque: Tobago, 10.00 €"></div>
          </a>
        </div>
        <div data-testid="grid-item">
          <a data-testid="i2--overlay-link" href="/items/2-etui">
            <div title="Étui guitare souple, marque: Sans marque, 12.00 €"></div>
          </a>
        </div>
        <div data-testid="grid-item">
          <a data-testid="i3--overlay-link" href="/items/3-guitare">
            <div title="Guitare 3/4 Yamaha avec sa housse, marque: Yamaha, 65.00 €"></div>
          </a>
        </div>
        <div data-testid="grid-item">
          <a data-testid="i4--overlay-link" href="/items/4-guitare2">
            <div title="Guitare classique + housse Tobago, marque: Stagg, 50.00 €"></div>
          </a>
        </div>
        """
        checker = VintedPriceChecker()
        with patch.object(checker, "_fetch_html", return_value=(200, bag_html)):
            res = checker.search_prices(["housse guitare 3 4"], min_matches=2)
        assert res["found"] is True
        assert res["count"] == 2
        assert res["max"] == 12.0
        assert res["median"] == 11.0
