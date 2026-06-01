#!/usr/bin/env bash
# CyberSense container entrypoint.
# - Initialises the SQLite schema on first run.
# - Applies additive migrations on every start (idempotent).
# - Optionally re-seeds the template / landing library on first boot.
# - Hands over to whatever CMD was provided (gunicorn by default).
set -euo pipefail

# Wait for the database (Postgres or SQLite) to be ready before any DB ops.
# For Postgres, the compose `depends_on: condition: service_healthy` already
# blocks until pg_isready returns 0 — but a quick connectivity-check here
# makes failures explicit during dev.
echo "[entrypoint] waiting for DB to accept connections..."
python - <<'PYEOF'
import os, sys, time
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

uri = os.environ.get("SQLALCHEMY_DATABASE_URI", "")
if not uri or uri.startswith("sqlite"):
    print("[entrypoint] using SQLite or default — no wait needed.")
    sys.exit(0)

deadline = time.time() + 30
while time.time() < deadline:
    try:
        engine = create_engine(uri)
        with engine.connect():
            pass
        print(f"[entrypoint] DB reachable.")
        sys.exit(0)
    except OperationalError as exc:
        print(f"[entrypoint] DB not ready yet: {exc.__class__.__name__}")
        time.sleep(1)
print("[entrypoint] DB never came up. Exiting.")
sys.exit(1)
PYEOF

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
