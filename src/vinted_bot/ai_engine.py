"""
AI Engine — Uses the Google GenAI Interactions API to analyze item photos
and generate structured Vinted listing data (clothing, tech, kitchenware, home, etc.).
"""

from __future__ import annotations

import base64
import json
import logging
from typing import Literal

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field

from .config import GEMINI_API_KEY, GEMINI_FALLBACK_MODELS, GEMINI_MODEL

logger = logging.getLogger(__name__)


class SuggestedPrice(BaseModel):
    min: float = Field(description="Fourchette basse réaliste en EUR.")
    max: float = Field(description="Fourchette haute réaliste en EUR.")
    recommande: float = Field(description="Prix de mise en vente recommandé en EUR.")
    explication: str = Field(description="Justification courte du prix sur le marché FR.")


class VintedListingSchema(BaseModel):
    titre: str = Field(
        description="Titre accrocheur <= 50 caractères avec mots-clés principaux + marque + détail clé."
    )
    description: str = Field(
        description="Description vendeuse en français avec état, caractéristiques, dimensions/taille estimées et hashtags."
    )
    categorie: str = Field(
        description="Chemin de catégorie Vinted France adapté (ex: Maison > Cuisine > Ustensiles & casseroles, Électronique > Audio, Hommes > Vêtements > Pulls & sweats)."
    )
    marque: str = Field(description="Nom exact de la marque visible ou 'Sans marque'.")
    taille: str = Field(
        description="Taille (XS/S/M/L/XL ou 38/40/42) pour vêtements/chaussures, ou 'N/A' / format/contenance (ex: 24 cm, 4L) pour objets."
    )
    etat: Literal[
        "Neuf avec étiquette",
        "Neuf sans étiquette",
        "Très bon état",
        "Bon état",
        "Satisfaisant",
    ] = Field(description="État Vinted estimé.")
    couleurs: list[str] = Field(description="Couleur principale et secondaire éventuelle.")
    matiere: str = Field(
        description="Matière principale (inox, fonte, verre, plastique, coton, cuir…)."
    )
    colis_format: Literal[
        "Petit colis (< 500g)",
        "Moyen colis (500g – 2kg)",
        "Grand colis (> 2kg)",
    ] = Field(description="Format d'expédition Vinted recommandé.")
    prix_suggere: SuggestedPrice
    mots_cles: list[str] = Field(description="5 à 8 mots-clés de recherche pertinents.")
    conseils_vente: str = Field(
        description="1 à 2 conseils concrets (photo manquante, emballage, détail à vérifier)."
    )
    recherche_vinted: str = Field(
        description="2 à 4 mots-clés français propres pour rechercher des articles similaires sur vinted.fr."
    )
    recherche_alternative: str = Field(
        default="",
        description="Requête Vinted plus large (2-3 mots) si la requête principale a peu de résultats.",
    )


class VintedAIEngine:
    """Analyze item photos with Gemini Vision and produce structured Vinted listings."""

    def __init__(self) -> None:
        http_opts = types.HttpOptions(
            timeout=30000,
            retry_options=types.HttpRetryOptions(attempts=1),
        )
        self.client = genai.Client(api_key=GEMINI_API_KEY, http_options=http_opts)
        self.model = GEMINI_MODEL
        self.fallback_models = GEMINI_FALLBACK_MODELS
        logger.info("AI engine ready (model: %s, fallbacks: %s)", self.model, self.fallback_models)

    def _model_chain(self) -> list[str]:
        chain: list[str] = []
        for candidate in [self.model, *self.fallback_models]:
            if candidate and candidate not in chain:
                chain.append(candidate)
        return chain or ["gemini-3.5-flash-lite"]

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
            user_hint:        optional free-text from the user (brand, size, defect…)
        """
        prompt = self._build_prompt(user_hint, len(image_bytes_list))

        input_parts: list[dict] = [{"type": "text", "text": prompt}]
        for img_bytes in image_bytes_list:
            mime = self._detect_mime(img_bytes)
            input_parts.append(
                {
                    "type": "image",
                    "data": base64.b64encode(img_bytes).decode("ascii"),
                    "mime_type": mime,
                }
            )

        logger.info(
            "Sending %d image(s) to Gemini%s",
            len(image_bytes_list),
            f" with hint: {user_hint}" if user_hint else "",
        )

        last_err: Exception | None = None
        for model in self._model_chain():
            try:
                interaction = self.client.interactions.create(
                    model=model,
                    input=input_parts,
                    store=False,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": VintedListingSchema.model_json_schema(),
                    },
                )
                parsed = self._parse_response(interaction.output_text or "")
                parsed["_model_used"] = model
                return parsed
            except genai_errors.APIError as err:
                code = getattr(err, "code", None)
                logger.warning("Gemini model %s failed (HTTP %s): %s", model, code, err)
                last_err = err
                if code in (400, 404, 429, 500, 502, 503, 504):
                    continue
                raise
            except Exception as err:
                logger.warning("Gemini model %s error: %s", model, err)
                last_err = err
                continue

        raise RuntimeError(f"Tous les modèles Gemini ont échoué ({last_err})")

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
            "les informations visibles sur chaque photo (étiquette, modèle, dessous, défauts)."
            if photo_count > 1
            else ""
        )

        return (
            "Tu es un expert en revente sur Vinted France (vêtements, chaussures, "
            "maison & cuisine/électroménager, high-tech/gaming, outils, sport, déco, loisirs).\n"
            "Tu connais parfaitement les prix du marché français, les catégories Vinted, "
            f"les formats de colis et les meilleures stratégies pour vendre vite.{multi_note}\n\n"
            "Analyse la/les photo(s) et génère une fiche produit COMPLÈTE et "
            "optimisée pour Vinted.\n\n"
            "⚠️ Réponds UNIQUEMENT avec un objet JSON valide — pas de texte, "
            "pas de balises markdown, rien d'autre que le JSON.\n\n"
            "Structure attendue :\n"
            "{\n"
            '    "titre": "Titre accrocheur <= 50 car. — marque + type + détail clé",\n'
            '    "description": "Description vendeuse en français. Inclure : type, marque, '
            "matière, dimensions/taille, état exact, couleur, compatibilité (ex: induction) "
            "et points forts. Honnête sur d'éventuelles traces d'usage. Terminer par des hashtags.\",\n"
            '    "categorie": "Catégorie Vinted (ex: Maison > Cuisine > Ustensiles & casseroles ou Hommes > Vêtements > Pulls & Sweats)",\n'
            '    "marque": "Nom exact de la marque visible ou Sans marque",\n'
            '    "taille": "XS / S / M / L / XL, pointure (38..45) ou contenance/dimension (ex: 24 cm) ou N/A",\n'
            '    "etat": "Neuf avec étiquette | Neuf sans étiquette | Très bon état '
            '| Bon état | Satisfaisant",\n'
            '    "couleurs": ["couleur principale", "secondaire si applicable"],\n'
            '    "matiere": "Matière principale (inox, fonte, coton, plastique, cuir…)",\n'
            '    "colis_format": "Petit colis (< 500g) | Moyen colis (500g – 2kg) | Grand colis (> 2kg)",\n'
            '    "prix_suggere": {\n'
            '        "min": 0,\n'
            '        "max": 0,\n'
            '        "recommande": 0,\n'
            '        "explication": "Justification courte du prix"\n'
            "    },\n"
            '    "mots_cles": ["5-8 mots-clés pertinents"],\n'
            '    "conseils_vente": "1-2 conseils concrets (photo de référence/dessous, emballage carton+bulle)",\n'
            '    "recherche_vinted": "2-4 mots-clés précis pour trouver des articles similaires sur vinted.fr",\n'
            '    "recherche_alternative": "Requête plus courte (2-3 mots) en secours"\n'
            "}" + hint_block + "\n\n"
            "RÈGLES :\n"
            "• Titre optimisé pour la recherche Vinted (mots-clés importants en premier, <= 50 car.)\n"
            "• Description honnête et complète — donne confiance à l'acheteur\n"
            "• Prix réaliste pour le marché de seconde main en France\n"
            "• Identifie marque/modèle via logo, étiquette, gravure au dos ou design\n"
            "• Pour un objet hors mode (cuisine, tech, outil), mets 'N/A' ou la taille/diamètre estimé dans 'taille'"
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
