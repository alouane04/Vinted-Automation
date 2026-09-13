.PHONY: run test lint format docker-build docker-run clean install install-dev help

# ── Default ───────────────────────────────────────────────
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

# ── Run ───────────────────────────────────────────────────
run: ## Start the Telegram bot
	PYTHONPATH=src python -m vinted_bot

# ── Quality ───────────────────────────────────────────────
lint: ## Run linter (ruff)
	ruff check src/ tests/
	ruff format --check src/ tests/

format: ## Auto-format code
	ruff format src/ tests/
	ruff check --fix src/ tests/

test: ## Run tests with coverage
	PYTHONPATH=src pytest tests/ -v --cov=src/vinted_bot --cov-report=term-missing

# ── Docker ────────────────────────────────────────────────
docker-build: ## Build Docker image
	docker build -t vinted-bot .

docker-run: ## Run with docker compose
	docker compose up -d

docker-stop: ## Stop docker compose
	docker compose down

docker-logs: ## Show container logs
	docker compose logs -f

# ── Setup ─────────────────────────────────────────────────
install: ## Install production dependencies
	pip install -r requirements.txt

install-dev: ## Install dev dependencies (lint, test)
	pip install -r requirements.txt
	pip install -r requirements-dev.txt
	pre-commit install

# ── Cleanup ───────────────────────────────────────────────
clean: ## Remove caches and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -delete 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache htmlcov coverage.xml .coverage
