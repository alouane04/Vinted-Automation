"""Tests for the VintedPriceChecker (price extraction / fallback logic)."""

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
