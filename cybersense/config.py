"""Configuration loaded from environment (with sane defaults for local dev)."""
import os
import warnings
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

_DEFAULT_SECRET_SENTINEL = "dev-only-change-me-NOT-FOR-PROD"


def _resolve_secret_key() -> str:
    val = os.environ.get("SECRET_KEY")
    if not val:
        warnings.warn(
            "SECRET_KEY env var not set — using insecure default. "
            "Set SECRET_KEY before any non-dev use. Sessions are NOT secure.",
            RuntimeWarning, stacklevel=2,
        )
        return _DEFAULT_SECRET_SENTINEL
    return val


def _truthy(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = _resolve_secret_key()

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "SQLALCHEMY_DATABASE_URI",
        f"sqlite:///{BASE_DIR / 'instance' / 'cybersense.sqlite'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Branding — single source of truth.
    # Each deployment sets these in .env. The whole UI and the in-app text
    # surface these instead of hard-coding any organisation's name.
    ORG_NAME = os.environ.get("ORG_NAME", "Your Organisation")
    ORG_SHORT = os.environ.get("ORG_SHORT", ORG_NAME)
    CYBERSENSE_DOMAIN = os.environ.get("CYBERSENSE_DOMAIN", "cybersense.local")

    PHISH_HOST = os.environ.get("PHISH_HOST", "127.0.0.1")
    PHISH_PORT = int(os.environ.get("PHISH_PORT", "5000"))
    PHISH_SCHEME = os.environ.get("PHISH_SCHEME", "http")

    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me-on-first-login")

    REPORT_MAILBOX = os.environ.get("REPORT_MAILBOX", "phishreport@example.com")

    KILLSWITCH_FILE = BASE_DIR / "instance" / "KILLSWITCH"

    # ── Session-cookie hardening ────────────────────────────────────────────
    # Secure=True means the cookie is HTTPS-only. Behind Cloudflare Tunnel
    # we always have HTTPS at the edge, so the default should be True. For
    # local non-TLS dev (Flask dev server on http://127.0.0.1:5000) set
    # SESSION_COOKIE_SECURE=0 in .env or browsers won't keep the session.
    SESSION_COOKIE_SECURE = _truthy("SESSION_COOKIE_SECURE", default=True)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")

    # ── CSRF (Flask-WTF) ───────────────────────────────────────────────────
    WTF_CSRF_TIME_LIMIT = None  # tie token validity to session lifetime
    WTF_CSRF_SSL_STRICT = True  # match scheme on TLS

    # Path to the docs/ folder — served via /admin/docs at runtime.
    DOCS_DIR = BASE_DIR / "docs"

    @property
    def phish_base_url(self) -> str:
        host = self.PHISH_HOST
        port = self.PHISH_PORT
        scheme = self.PHISH_SCHEME
        default_port = (scheme == "https" and port == 443) or (scheme == "http" and port == 80)
        return f"{scheme}://{host}" if default_port else f"{scheme}://{host}:{port}"


def is_killswitch_active() -> bool:
    """Module-level helper so callers don't need to instantiate Config."""
    if os.environ.get("KILLSWITCH", "0") == "1":
        return True
    return Config.KILLSWITCH_FILE.exists()
