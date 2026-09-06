"""
AI Engine — Uses the Google GenAI SDK to analyze clothing photos
and generate structured Vinted listing data.
"""

import json
import logging

from google import genai
from google.genai import types

from .config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)


class VintedAIEngine:
    """Analyze clothing photos with Gemini Vision and produce Vinted listings."""

    def __init__(self) -> None:
        self.client = genai.Client(api_key=GEMINI_API_KEY)
        self.model = GEMINI_MODEL
        logger.info("AI engine ready (model: %s)", self.model)

    # ── public ────────────────────────────────────────────

    def analyze_item(
        self,
        image_bytes_list: list[bytes],
        user_hint: str | None = None,
    ) -> dict:
        """
        Send one-or-more photos to Gemini and return a structured listing dict.

        Args:
            image_bytes_list: raw bytes of each photo
            user_hint:        optional free-text from the user (brand, size…)
        """
        prompt = self._build_prompt(user_hint, len(image_bytes_list))

        contents: list[str | types.Part] = [prompt]
        for img_bytes in image_bytes_list:
            mime = self._detect_mime(img_bytes)
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))

        logger.info(
            "Sending %d image(s) to Gemini%s",
            len(image_bytes_list),
            f" with hint: {user_hint}" if user_hint else "",
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
        )
        return self._parse_response(response.text)

    # ── prompt ────────────────────────────────────────────

    @staticmethod
    def _build_prompt(user_hint: str | None, photo_count: int) -> str:
        hint_block = (
            f"\n\nℹ️ Information supplémentaire fournie par le vendeur : {user_hint}"
            if user_hint
            else ""
        )
        multi_note = (
            "\nPlusieurs photos sont fournies — combine intelligemment "
            "les informations visibles sur chaque photo."
            if photo_count > 1
            else ""
        )

        return (
            "Tu es un expert en vente de vêtements et accessoires de seconde main "
            "sur Vinted France.\n"
            "Tu connais parfaitement les prix du marché français, les tendances "
            f"et les meilleures stratégies pour vendre vite.{multi_note}\n\n"
            "Analyse la/les photo(s) et génère une fiche produit COMPLÈTE et "
            "optimisée pour Vinted.\n\n"
            "⚠️ Réponds UNIQUEMENT avec un objet JSON valide — pas de texte, "
            "pas de balises markdown, rien d'autre que le JSON.\n\n"
            "Structure attendue :\n"
            "{\n"
            '    "titre": "Titre accrocheur ≤ 50 car. — inclure marque + type + détail clé",\n'
            '    "description": "Description vendeuse en français. Inclure : type, marque, '
            'matière, taille, état, couleur, coupe, style. Être honnête. Terminer par des hashtags.",\n'
            '    "categorie": "Catégorie Vinted (ex: Hommes > Vêtements > Pulls & Sweats)",\n'
            '    "marque": "Nom exact de la marque ou Sans marque",\n'
            '    "taille": "XS / S / M / L / XL / XXL ou taille numérique (38, 40, 42…)",\n'
            '    "etat": "Neuf avec étiquette | Neuf sans étiquette | Très bon état '
            '| Bon état | Satisfaisant",\n'
            '    "couleurs": ["couleur principale", "secondaire si applicable"],\n'
            '    "matiere": "Matière principale (coton, polyester, laine…)",\n'
            '    "prix_suggere": {\n'
            '        "min": 0,\n'
            '        "max": 0,\n'
            '        "recommande": 0,\n'
            '        "explication": "Justification courte du prix"\n'
            "    },\n"
            '    "mots_cles": ["5-8 mots-clés pertinents"],\n'
            '    "conseils_vente": "1-2 conseils concrets pour vendre plus vite",\n'
            '    "recherche_vinted": "Termes de recherche pour trouver des articles '
            'similaires sur Vinted"\n'
            "}" + hint_block + "\n\n"
            "RÈGLES :\n"
            "• Titre optimisé pour la recherche Vinted (mots-clés importants en premier)\n"
            "• Description honnête et complète — donne envie d'acheter\n"
            "• Prix réaliste pour le marché de seconde main en France\n"
            "• Identifie la marque via logo, étiquette, style ou détails visibles\n"
            "• Adapte le genre (Hommes / Femmes / Enfants) selon l'article"
        )

    # ── helpers ───────────────────────────────────────────

    @staticmethod
    def _detect_mime(data: bytes) -> str:
        """Detect image MIME type from magic bytes."""
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if data[:2] == b"\xff\xd8":
            return "image/jpeg"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data[:3] == b"GIF":
            return "image/gif"
        return "image/jpeg"

    @staticmethod
    def _parse_response(raw: str) -> dict:
        """Extract and parse JSON from Gemini's response."""
        text = raw.strip()

        # Strip optional markdown fences
        for prefix in ("```json", "```"):
            if text.startswith(prefix):
                text = text[len(prefix) :]
                break
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        # First try: direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Second try: locate outermost { … }
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass

        raise ValueError(
            "Impossible de parser la réponse de l'IA. Réessayez avec une photo plus claire."
        )
