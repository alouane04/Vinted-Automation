<div align="center">

# 🏷️ Vinted Auto-Listing Bot

**Generate complete Vinted listings from clothing photos using AI — in seconds.**

[![CI](https://github.com/YOUR_USERNAME/vinted-automation/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/vinted-automation/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-ready-2496ED.svg?logo=docker&logoColor=white)](./Dockerfile)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

---

*Send a photo on Telegram → AI analyzes it → get a ready-to-paste Vinted listing*

</div>

## 📸 How It Works

```mermaid
flowchart LR
    A["📱 Photo\n(Telegram)"] --> B["🤖 Bot\n(Python)"]
    B --> C["🧠 Gemini\nVision AI"]
    C --> D["📋 Listing\n(JSON)"]
    B --> E["💰 Vinted\nPrice Check"]
    D --> F["📨 Formatted\nMessage"]
    E --> F
    F --> G["📱 Copy & Paste\ninto Vinted"]

    style A fill:#7C3AED,color:#fff
    style C fill:#4285F4,color:#fff
    style E fill:#09B1BA,color:#fff
    style G fill:#09B1BA,color:#fff
```

## ✨ Features

| Feature | Description |
|:--------|:------------|
| 📸 **Multi-photo analysis** | Send 1–5 photos — the AI combines all visual info |
| 🧠 **AI-powered** | Google Gemini Vision detects brand, size, condition, material |
| 💰 **Price comparison** | Auto-searches Vinted for similar items to suggest competitive pricing |
| 📋 **Copy-paste ready** | Tap any field on mobile to copy it directly |
| 🇫🇷 **French output** | Listings generated in French for Vinted France |
| 🐳 **Dockerized** | One-command deployment with Docker Compose |
| 🧪 **Tested** | Unit tests with pytest + coverage |
| 🔍 **Linted** | Code quality enforced with ruff |

## 🏗️ Architecture

```
src/vinted_bot/
├── bot.py              ← Telegram bot handlers + multi-photo buffering
├── ai_engine.py        ← Google Gemini Vision integration
├── price_checker.py    ← Vinted market price scraper (best-effort)
├── formatter.py        ← Telegram message formatting
├── config.py           ← Environment-based configuration
├── __main__.py          ← Entry point (python -m vinted_bot)
└── __init__.py
```

```
.github/workflows/
└── ci.yml              ← CI pipeline: Lint → Test → Docker Build → Security Audit
```

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- A Telegram bot token ([get one from @BotFather](https://t.me/botfather))
- A Gemini API key ([free at aistudio.google.com](https://aistudio.google.com/apikey))

### Option 1: Local

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/vinted-automation.git
cd vinted-automation

# Install
make install

# Configure
cp .env.example .env
# Edit .env → paste your TELEGRAM_BOT_TOKEN and GEMINI_API_KEY

# Run
make run
```

### Option 2: Docker

```bash
cp .env.example .env
# Edit .env with your API keys

make docker-build
make docker-run
```

### Option 3: Docker Compose (production)

```bash
docker compose up -d
docker compose logs -f
```

## 🧪 Development

```bash
# Install dev dependencies
make install-dev

# Run tests
make test

# Lint
make lint

# Auto-format
make format

# See all commands
make help
```

### CI/CD Pipeline

The GitHub Actions pipeline runs on every push and PR:

```mermaid
flowchart LR
    A[Push / PR] --> B[🔍 Lint]
    B --> C[🧪 Test]
    C --> D[🐳 Docker Build]
    B --> E[🔒 Security Audit]

    style B fill:#F59E0B,color:#000
    style C fill:#10B981,color:#fff
    style D fill:#3B82F6,color:#fff
    style E fill:#EF4444,color:#fff
```

| Stage | Tool | Purpose |
|:------|:-----|:--------|
| Lint | `ruff` | Code style + import sorting |
| Test | `pytest` | Unit tests with coverage report |
| Docker | `docker build` | Verify image builds correctly |
| Security | `pip-audit` | Check for vulnerable dependencies |

## ⚙️ Configuration

| Variable | Description | Default |
|:---------|:------------|:--------|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather | *required* |
| `GEMINI_API_KEY` | Google Gemini API key | *required* |
| `VINTED_COUNTRY` | Country code (`fr`, `be`, `de`…) | `fr` |
| `GEMINI_MODEL` | AI model to use | `gemini-3.6-flash` |

## 📋 Generated Listing Example

```
✨ ANNONCE VINTED PRÊTE ✨
━━━━━━━━━━━━━━━━━━━━━━
📌 Titre :  Nike Air Force 1 Blanches - 42
📝 Description :  Baskets Nike Air Force 1 en cuir blanc...

📋 DÉTAILS À REMPLIR :
  📂 Catégorie : Hommes > Chaussures > Baskets
  🏷️ Marque : Nike
  📏 Taille : 42
  ✅ État : Bon état
  🎨 Couleur(s) : Blanc
  🧵 Matière : Cuir
━━━━━━━━━━━━━━━━━━━━━━
💰 PRIX SUGGÉRÉ :
  🎯 Recommandé : 45€
  📊 Fourchette : 35€ – 55€
```

## ⚠️ Disclaimer

This bot **does not** automatically publish to Vinted. It generates listings for manual copy-paste, keeping your account 100% safe from anti-bot detection.

## 📄 License

[MIT](./LICENSE) — feel free to use, modify, and share.
