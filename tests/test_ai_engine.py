"""Tests for the VintedAIEngine (parsing / helpers — no API calls)."""

import pytest

from vinted_bot.ai_engine import VintedAIEngine

# ── _parse_response ───────────────────────────────────────


class TestParseResponse:
    """Test JSON extraction from various Gemini output formats."""

    def test_clean_json(self):
        raw = '{"titre": "Test", "marque": "Nike"}'
        result = VintedAIEngine._parse_response(raw)
        assert result["titre"] == "Test"
        assert result["marque"] == "Nike"

    def test_json_with_markdown_fence(self):
        raw = '```json\n{"titre": "Test"}\n```'
        result = VintedAIEngine._parse_response(raw)
        assert result["titre"] == "Test"

    def test_json_with_plain_fence(self):
        raw = '```\n{"titre": "Test"}\n```'
        result = VintedAIEngine._parse_response(raw)
        assert result["titre"] == "Test"

    def test_json_with_surrounding_text(self):
        raw = 'Here is the JSON:\n{"titre": "Test"}\nHope this helps!'
        result = VintedAIEngine._parse_response(raw)
        assert result["titre"] == "Test"

    def test_nested_json(self):
        raw = '{"titre": "X", "prix_suggere": {"min": 10, "max": 20, "recommande": 15}}'
        result = VintedAIEngine._parse_response(raw)
        assert result["prix_suggere"]["recommande"] == 15

    def test_invalid_json_raises(self):
        with pytest.raises(ValueError, match="Impossible de parser"):
            VintedAIEngine._parse_response("this is not json at all")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            VintedAIEngine._parse_response("")

    def test_whitespace_handling(self):
        raw = '   \n  {"titre": "Test"}  \n  '
        result = VintedAIEngine._parse_response(raw)
        assert result["titre"] == "Test"


# ── _detect_mime ──────────────────────────────────────────


class TestDetectMime:
    """Test image MIME type detection from magic bytes."""

    def test_jpeg(self):
        data = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        assert VintedAIEngine._detect_mime(data) == "image/jpeg"

    def test_png(self):
        data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        assert VintedAIEngine._detect_mime(data) == "image/png"

    def test_webp(self):
        data = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 100
        assert VintedAIEngine._detect_mime(data) == "image/webp"

    def test_gif(self):
        data = b"GIF89a" + b"\x00" * 100
        assert VintedAIEngine._detect_mime(data) == "image/gif"

    def test_unknown_defaults_to_jpeg(self):
        data = b"\x00\x01\x02\x03" + b"\x00" * 100
        assert VintedAIEngine._detect_mime(data) == "image/jpeg"


# ── _build_prompt ─────────────────────────────────────────


class TestBuildPrompt:
    def test_single_photo_no_hint(self):
        prompt = VintedAIEngine._build_prompt(None, 1)
        assert "Vinted France" in prompt
        assert "Plusieurs photos" not in prompt

    def test_multi_photo(self):
        prompt = VintedAIEngine._build_prompt(None, 3)
        assert "Plusieurs photos" in prompt

    def test_with_hint(self):
        prompt = VintedAIEngine._build_prompt("Nike taille 42", 1)
        assert "Nike taille 42" in prompt

    def test_contains_json_schema(self):
        prompt = VintedAIEngine._build_prompt(None, 1)
        assert '"titre"' in prompt
        assert '"prix_suggere"' in prompt
        assert '"colis_format"' in prompt
        assert '"recherche_alternative"' in prompt

    def test_french_rules(self):
        prompt = VintedAIEngine._build_prompt(None, 1)
        assert "RÈGLES" in prompt
        assert "cuisine" in prompt
