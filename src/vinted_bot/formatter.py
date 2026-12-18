"""
Formatter — turns the AI listing dict into HTML Telegram messages
with tap-to-copy <code> and <pre> blocks safe from special characters (_, *, [, ]).
"""

from __future__ import annotations

import html


class ListingFormatter:
    """Format listing data into Telegram HTML messages."""

    SEP = "━━━━━━━━━━━━━━━━━━━━━━"

    # ── main listing ──────────────────────────────────────

    @classmethod
    def format_listing(cls, listing: dict, price_data: dict | None = None) -> str:
        parts: list[str] = []
        e = html.escape

        parts.append("✨ <b>ANNONCE VINTED PRÊTE</b> ✨")
        parts.append(cls.SEP)

        titre = str(listing.get("titre") or "N/A")
        desc = str(listing.get("description") or "N/A")
        parts.append(f"📌 <b>Titre :</b>\n<code>{e(titre)}</code>")
        parts.append("")
        parts.append(f"📝 <b>Description :</b>\n<pre>{e(desc)}</pre>")
        parts.append(cls.SEP)

        parts.append("📋 <b>DÉTAILS À REMPLIR :</b>")
        fields = [
            ("📂", "Catégorie", listing.get("categorie")),
            ("🏷️", "Marque", listing.get("marque")),
            ("📏", "Taille / Format", listing.get("taille")),
            ("✅", "État", listing.get("etat")),
            ("🎨", "Couleur(s)", cls._join(listing.get("couleurs"))),
            ("🧵", "Matière", listing.get("matiere")),
            ("📦", "Colis", listing.get("colis_format")),
        ]
        for icon, label, value in fields:
            if value:
                parts.append(f"  {icon} {label} : <code>{e(str(value))}</code>")
        parts.append(cls.SEP)

        parts.append("💰 <b>PRIX SUGGÉRÉ (IA) :</b>")
        prix = listing.get("prix_suggere") or {}
        if prix:
            parts.append(f"  🎯 Recommandé : <code>{e(str(prix.get('recommande', '?')))}€</code>")
            parts.append(
                f"  📊 Fourchette : <code>{e(str(prix.get('min', '?')))}€ – {e(str(prix.get('max', '?')))}€</code>"
            )
            expl = prix.get("explication")
            if expl:
                parts.append(f"  💡 <i>{e(str(expl))}</i>")

        if price_data and price_data.get("found"):
            parts.append("")
            q_used = price_data.get("query_used")
            header_q = f" ({e(str(q_used))})" if q_used else ""
            parts.append(f"📈 <b>COMPARAISON MARCHÉ VINTED{header_q} :</b>")
            parts.append(f"  🔢 {price_data['count']} articles similaires")
            if price_data.get("p25") is not None:
                parts.append(
                    f"  💵 P25 / Médian : <code>{price_data['p25']}€</code> – <code>{price_data['median']}€</code>"
                )
            else:
                parts.append(f"  📊 Médian : <code>{price_data['median']}€</code>")
            parts.append(
                f"  📊 Min / Moyen / Max : <code>{price_data['min']}€</code> / <code>{price_data['avg']}€</code> / <code>{price_data['max']}€</code>"
            )
            if price_data.get("avg_favorites") is not None:
                parts.append(f"  ❤️ Favoris moyens : <code>{price_data['avg_favorites']} ♥</code>")
            url = price_data.get("search_url")
            if url:
                parts.append(f'  🔗 <a href="{e(str(url), quote=True)}">Voir sur Vinted</a>')
        elif price_data and not price_data.get("found"):
            parts.append(
                f"\n  ℹ️ <i>{e(str(price_data.get('reason', 'Comparaison non disponible')))}</i>"
            )
        parts.append(cls.SEP)

        mots = listing.get("mots_cles", [])
        if mots:
            tags = " ".join(f"#{str(w).replace(' ', '')}" for w in mots)
            parts.append(f"🔍 <b>Mots-clés :</b> <code>{e(tags)}</code>")

        rech = listing.get("recherche_vinted")
        if rech:
            parts.append(f"🔎 <b>Recherche Vinted :</b> <code>{e(str(rech))}</code>")

        conseil = listing.get("conseils_vente")
        if conseil:
            parts.append(f"\n💡 <b>Conseil :</b> <i>{e(str(conseil))}</i>")

        parts.append("\n<i>Appuyez sur les blocs pour copier</i> ☝️")
        return "\n".join(parts)

    # ── status / helper messages ──────────────────────────

    @staticmethod
    def format_processing(photo_count: int = 1) -> str:
        if photo_count <= 1:
            return (
                "⏳ <b>Analyse en cours…</b>\n\n"
                "🔍 Identification de l'article\n"
                "🧠 Génération de l'annonce\n"
                "💰 Recherche des prix du marché"
            )
        return (
            f"⏳ <b>Analyse de {photo_count} photos en cours…</b>\n\n"
            "🔍 Identification de l'article\n"
            "🧠 Combinaison des informations\n"
            "💰 Recherche des prix du marché"
        )

    @staticmethod
    def format_error(error_msg: str) -> str:
        return (
            "❌ <b>Erreur lors de l'analyse</b>\n\n"
            f"<i>{html.escape(str(error_msg))}</i>\n\n"
            "💡 <b>Conseils :</b>\n"
            "• Photo claire et bien éclairée\n"
            "• Montrez l'article en entier (+ dessous / étiquette)\n"
            "• Ajoutez un commentaire si besoin (ex: <i>Tefal 24cm, induction</i>)\n"
            "• Réessayez avec une meilleure photo"
        )

    @staticmethod
    def format_welcome() -> str:
        return (
            "👋 <b>Bienvenue sur Vinted Auto-Listing Bot !</b>\n\n"
            "🎯 <b>Comment ça marche :</b>\n"
            "1️⃣ Envoyez 1 à 5 photos de votre article (mode, cuisine, tech, maison…)\n"
            "2️⃣ Ajoutez une légende si besoin (ex: <i>Tefal 26cm, jamais servi</i>)\n"
            "3️⃣ L'IA génère l'annonce complète + prix marché Vinted France\n"
            "4️⃣ Appuyez sur les champs pour copier-coller dans Vinted !\n\n"
            "📸 <b>Conseils photo :</b>\n"
            "• Vue complète de face\n"
            "• Étiquette, logo ou gravure au dos\n"
            "• Détails ou défauts éventuels\n"
            "• Bonne lumière naturelle\n\n"
            "📎 /start · /help — ce message"
        )

    # ── private ───────────────────────────────────────────

    @staticmethod
    def _join(lst: list | None) -> str | None:
        if not lst:
            return None
        return ", ".join(str(x) for x in lst)
