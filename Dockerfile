# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────────────────────
#  CyberSense  ·  multi-stage build  ·  non-root runtime  ·  Python 3.12-slim
# ─────────────────────────────────────────────────────────────────────────────

# ── Stage 1: build dependencies into a venv ──────────────────────────────────
FROM python:3.14-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Install only what's needed to compile any wheels we don't get pre-built.
RUN apt-get update \
 && apt-get install --no-install-recommends -y build-essential \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install -r requirements.txt

# ── Stage 2: minimal runtime ─────────────────────────────────────────────────
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    FLASK_APP=cybersense.app:create_app

# curl for healthchecks; tini for proper PID 1 signal handling;
# libpango + fonts for WeasyPrint PDF rendering;
# libpq5 for psycopg2 -> Postgres connectivity.
RUN apt-get update \
 && apt-get install --no-install-recommends -y \
      curl tini \
      libpango-1.0-0 libpangoft2-1.0-0 \
      fonts-dejavu-core \
      libpq5 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --shell /sbin/nologin --uid 10001 cybersense

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY --chown=cybersense:cybersense cybersense ./cybersense
COPY --chown=cybersense:cybersense seed.py ./seed.py
COPY --chown=cybersense:cybersense tools ./tools
COPY --chown=cybersense:cybersense docs ./docs
COPY --chown=cybersense:cybersense docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh \
 && mkdir -p /app/instance /app/instance/caught_mail \
 && chown -R cybersense:cybersense /app/instance

USER cybersense
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:5000/healthz | grep -E '^200$' > /dev/null || exit 1

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", \
     "--access-logfile", "-", "--error-logfile", "-", \
     "cybersense.app:create_app()"]
