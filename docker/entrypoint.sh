#!/usr/bin/env bash
# CyberSense container entrypoint.
# - Initialises the SQLite schema on first run.
# - Applies additive migrations on every start (idempotent).
# - Optionally re-seeds the template / landing library on first boot.
# - Hands over to whatever CMD was provided (gunicorn by default).
set -euo pipefail

echo "[entrypoint] db-init (idempotent)..."
flask db-init

echo "[entrypoint] db-migrate (idempotent ALTER TABLEs)..."
flask db-migrate

echo "[entrypoint] ensure-admin (creates default user on first boot)..."
flask ensure-admin

if [[ "${CYBERSENSE_SEED_ON_BOOT:-0}" == "1" ]]; then
    echo "[entrypoint] CYBERSENSE_SEED_ON_BOOT=1 -> running seed.py..."
    python seed.py || echo "[entrypoint] seed.py reported a non-zero exit; continuing."
fi

if [[ -n "${CYBERSENSE_DOMAIN:-}" ]]; then
    echo "[entrypoint] CYBERSENSE_DOMAIN=${CYBERSENSE_DOMAIN}"
fi
if [[ -n "${PHISH_HOST:-}" ]]; then
    echo "[entrypoint] PHISH_HOST=${PHISH_HOST}  scheme=${PHISH_SCHEME:-https}  port=${PHISH_PORT:-443}"
fi

echo "[entrypoint] exec $*"
exec "$@"
