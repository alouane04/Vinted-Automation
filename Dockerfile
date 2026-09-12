# ── Multi-stage Dockerfile ────────────────────────────────
# Stage 1: Install dependencies
# Stage 2: Slim runtime image
# ──────────────────────────────────────────────────────────

FROM python:3.11-slim AS builder

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ──────────────────────────────────────────────────────────
FROM python:3.11-slim

LABEL maintainer="Eli"
LABEL description="Vinted Auto-Listing Telegram Bot"

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy source code
COPY src/ src/
COPY pyproject.toml .

ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import vinted_bot; print('ok')" || exit 1

CMD ["python", "-m", "vinted_bot"]
