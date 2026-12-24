"""Tests for the ListingFormatter."""

import pytest

from vinted_bot.formatter import ListingFormatter

# ── fixtures ──────────────────────────────────────────────


@pytest.fixture
def fmt():
    return ListingFormatter()


@pytest.fixture
def sample_listing():
    """A realistic AI-generated listing dict."""
    return {
        "titre": "Pull Ralph Lauren Bleu Marine - M",
        "description": (
            "Pull col rond Ralph Lauren en coton. Couleur bleu marine. "
            "Très bon état, porté quelques fois. Taille M. "
            "#ralphlauren #pull #coton"
        ),
        "categorie": "Hommes > Vêtements > Pulls & Sweats",
        "marque": "Ralph Lauren",
        "taille": "M",
        "etat": "Très bon état",
        "couleurs": ["Bleu marine"],
        "matiere": "Coton",
        "colis_format": "Moyen colis (500g – 2kg)",
        "prix_suggere": {
            "min": 20,
            "max": 35,
            "recommande": 28,
            "explication": "Prix moyen marché pour ce type d'article",
        },
        "mots_cles": ["ralph lauren", "pull", "coton", "bleu marine", "homme"],
        "conseils_vente": "Photographiez l'étiquette pour prouver l'authenticité.",
        "recherche_vinted": "ralph lauren pull homme M",
    }


@pytest.fixture
def sample_price_data():
    return {
        "found": True,
        "count": 15,
        "min": 12.0,
        "max": 45.0,
        "avg": 26.5,
        "median": 25.0,
        "search_url": "https://www.vinted.fr/catalog?search_text=ralph+lauren+pull",
    }


# ── format_listing ────────────────────────────────────────


class TestFormatListing:
    def test_contains_title(self, fmt, sample_listing):
        result = fmt.format_listing(sample_listing)
        assert "Pull Ralph Lauren Bleu Marine - M" in result

    def test_contains_description(self, fmt, sample_listing):
        result = fmt.format_listing(sample_listing)
        assert "Pull col rond Ralph Lauren" in result

    def test_contains_all_fields(self, fmt, sample_listing):
        result = fmt.format_listing(sample_listing)
        for field in ["Ralph Lauren", "Coton", "Très bon état", "Bleu marine", "Moyen colis"]:
            assert field in result, f"Missing field: {field}"

    def test_escapes_html_special_chars(self, fmt, sample_listing):
        sample_listing["description"] = "État <neuf> & taille_M #test_tag"
        result = fmt.format_listing(sample_listing)
        assert "&lt;neuf&gt; &amp; taille_M" in result
        assert "<b>" in result

    def test_contains_price(self, fmt, sample_listing):
        result = fmt.format_listing(sample_listing)
        assert "28€" in result
        assert "20€" in result

    def test_with_market_prices(self, fmt, sample_listing, sample_price_data):
        result = fmt.format_listing(sample_listing, sample_price_data)
        assert "COMPARAISON MARCHÉ" in result
        assert "15 articles similaires" in result
        assert "12.0€" in result
        assert "https://www.vinted.fr/catalog?search_text=ralph+lauren+pull" in result

    def test_without_market_prices(self, fmt, sample_listing):
        fallback = {"found": False, "reason": "Connexion impossible"}
        result = fmt.format_listing(sample_listing, fallback)
        assert "Connexion impossible" in result

    def test_empty_listing(self, fmt):
        result = fmt.format_listing({})
        assert "ANNONCE VINTED PRÊTE" in result
        assert "N/A" in result

    def test_missing_optional_fields(self, fmt):
        minimal = {"titre": "Test", "description": "Desc"}
        result = fmt.format_listing(minimal)
        assert "Test" in result
        assert "Desc" in result

    def test_keywords_formatted_as_hashtags(self, fmt, sample_listing):
        result = fmt.format_listing(sample_listing)
        assert "#ralphlauren" in result
        assert "#pull" in result


# ── format_processing ─────────────────────────────────────


class TestFormatProcessing:
    def test_single_photo(self, fmt):
        result = fmt.format_processing(1)
        assert "Analyse en cours" in result

    def test_multiple_photos(self, fmt):
        result = fmt.format_processing(3)
        assert "3 photos" in result

    def test_default_is_single(self, fmt):
        result = fmt.format_processing()
        assert "Analyse en cours" in result


# ── format_error ──────────────────────────────────────────


class TestFormatError:
    def test_contains_error_message(self, fmt):
        result = fmt.format_error("Something broke")
        assert "Something broke" in result
        assert "Erreur" in result

    def test_contains_tips(self, fmt):
        result = fmt.format_error("err")
        assert "Photo claire" in result


# ── format_welcome ────────────────────────────────────────


class TestFormatWelcome:
    def test_contains_instructions(self, fmt):
        result = fmt.format_welcome()
        assert "Comment ça marche" in result
        assert "/start" in result

    def test_nonempty(self, fmt):
        assert len(fmt.format_welcome()) > 100
