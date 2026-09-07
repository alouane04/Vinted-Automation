"""
Formatter — turns the raw AI listing dict into beautifully formatted
Telegram messages with copy-pasteable fields.

Telegram's inline ``code`` blocks are tappable on mobile → instant copy.
"""

from __future__ import annotations


class ListingFormatter:
    """Format listing data into Telegram-friendly messages."""

    SEP = "━━━━━━━━━━━━━━━━━━━━━━"

    # ── main listing ──────────────────────────────────────

    @classmethod
    def format_listing(cls, listing: dict, price_data: dict | None = None) -> str:
        parts: list[str] = []

        # Header
        parts.append("✨ *ANNONCE VINTED PRÊTE* ✨")
        parts.append(cls.SEP)

        # Title & Description (the big copy-paste blocks)
        parts.append(f"📌 *Titre :*\n`{listing.get('titre', 'N/A')}`")
        parts.append("")
        parts.append(f"📝 *Description :*\n`{listing.get('description', 'N/A')}`")
        parts.append(cls.SEP)

        # Quick-fill fields
        parts.append("📋 *DÉTAILS À REMPLIR :*")
        fields = [
            ("📂", "Catégorie", listing.get("categorie")),
            ("🏷️", "Marque", listing.get("marque")),
            ("📏", "Taille", listing.get("taille")),
            ("✅", "État", listing.get("etat")),
            ("🎨", "Couleur(s)", cls._join(listing.get("couleurs"))),
            ("🧵", "Matière", listing.get("matiere")),
        ]
        for icon, label, value in fields:
            if value:
                parts.append(f"  {icon} {label} : `{value}`")
        parts.append(cls.SEP)

        # AI price suggestion
        parts.append("💰 *PRIX SUGGÉRÉ (IA) :*")
        prix = listing.get("prix_suggere", {})
        if prix:
            parts.append(f"  🎯 Recommandé : `{prix.get('recommande', '?')}€`")
            parts.append(f"  📊 Fourchette : `{prix.get('min', '?')}€ – {prix.get('max', '?')}€`")
            expl = prix.get("explication")
            if expl:
                parts.append(f"  💡 _{expl}_")

        # Market comparison
        if price_data and price_data.get("found"):
            parts.append("")
            parts.append("📈 *COMPARAISON MARCHÉ VINTED :*")
            parts.append(f"  🔢 {price_data['count']} articles similaires")
            parts.append(f"  ⬇️  Min : `{price_data['min']}€`")
            parts.append(f"  ⬆️  Max : `{price_data['max']}€`")
            parts.append(f"  📊 Moyen : `{price_data['avg']}€`")
            parts.append(f"  📊 Médian : `{price_data['median']}€`")
            url = price_data.get("search_url")
            if url:
                parts.append(f"  🔗 [Voir sur Vinted]({url})")
        elif price_data and not price_data.get("found"):
            parts.append(f"\n  ℹ️ _{price_data.get('reason', 'Comparaison non disponible')}_")
        parts.append(cls.SEP)

        # Keywords
        mots = listing.get("mots_cles", [])
        if mots:
            tags = " ".join(f"#{w.replace(' ', '')}" for w in mots)
            parts.append(f"🔍 *Mots-clés :* `{tags}`")

        # Suggested search
        rech = listing.get("recherche_vinted")
        if rech:
            parts.append(f"🔎 *Recherche Vinted :* `{rech}`")

        # Selling tips
        conseil = listing.get("conseils_vente")
        if conseil:
            parts.append(f"\n💡 *Conseil :* _{conseil}_")

        parts.append("\n_Appuyez sur les zones grises pour copier_ ☝️")
        return "\n".join(parts)

    # ── status / helper messages ──────────────────────────

    @staticmethod
    def format_processing(photo_count: int = 1) -> str:
        if photo_count <= 1:
            return (
                "⏳ *Analyse en cours…*\n\n"
                "🔍 Identification de l'article\n"
                "🧠 Génération de l'annonce\n"
                "💰 Recherche des prix du marché"
            )
        return (
            f"⏳ *Analyse de {photo_count} photos en cours…*\n\n"
            "🔍 Identification de l'article\n"
            "🧠 Combinaison des informations\n"
            "💰 Recherche des prix du marché"
        )

    @staticmethod
    def format_error(error_msg: str) -> str:
        return (
            "❌ *Erreur lors de l'analyse*\n\n"
            f"_{error_msg}_\n\n"
            "💡 *Conseils :*\n"
            "• Photo claire et bien éclairée\n"
            "• Montrez l'article en entier\n"
            "• Incluez l'étiquette marque / taille\n"
            "• Réessayez avec une meilleure photo"
        )

    @staticmethod
    def format_welcome() -> str:
        return (
            "👋 *Bienvenue sur Vinted Auto-Listing Bot !*\n\n"
            "🎯 *Comment ça marche :*\n"
            "1️⃣ Envoyez une ou plusieurs photos de votre article\n"
            "2️⃣ Ajoutez un commentaire si besoin (ex: _Nike, taille M_)\n"
            "3️⃣ L'IA génère votre annonce complète\n"
            "4️⃣ Copiez-collez dans Vinted — c'est fait !\n\n"
            "📸 *Conseils photo :*\n"
            "• Vue complète de face\n"
            "• Étiquette (marque / taille)\n"
            "• Détails ou défauts éventuels\n"
            "• Bonne lumière naturelle\n\n"
            "💡 Envoyez plusieurs photos d'un coup pour "
            "une analyse plus complète !\n\n"
            "📎 /start · /help — ce message"
        )

    # ── private ───────────────────────────────────────────

    @staticmethod
    def _join(lst: list | None) -> str | None:
        if not lst:
            return None
        return ", ".join(str(x) for x in lst)
