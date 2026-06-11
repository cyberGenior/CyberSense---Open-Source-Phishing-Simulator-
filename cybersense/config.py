"""Configuration loaded from environment (with sane defaults for local dev)."""
import os
import re
import time
import warnings
from pathlib import Path
from threading import Lock

BASE_DIR = Path(__file__).resolve().parent.parent

_DEFAULT_SECRET_SENTINEL = "dev-only-change-me-NOT-FOR-PROD"

# ── Tunnel-URL auto-discovery ───────────────────────────────────────────────
# When cybersense runs behind a Cloudflare quick-tunnel, the public URL rotates
# on every cloudflared restart. To keep click links live without the operator
# having to copy the new URL into .env and restart, we mount cloudflared's
# logfile read-only into this container and parse the latest trycloudflare.com
# URL from it.
#
# Precedence (highest first):
#   1. PUBLIC_BASE_URL env var       — explicit override; required for named-tunnel mode
#   2. Latest URL in the shared log  — quick-tunnel auto-discovery
#   3. PHISH_HOST/PORT/SCHEME env    — fallback (legacy / non-Docker dev)
_TUNNEL_LOG_PATH = Path(os.environ.get(
    "CLOUDFLARED_LOG_PATH",
    "/var/log/cloudflared/cloudflared.log",
))
_TUNNEL_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
_TUNNEL_CACHE_TTL_SECONDS = 30
_tunnel_cache: tuple[float, str | None] = (0.0, None)
_tunnel_cache_lock = Lock()


def _discover_tunnel_base_url() -> str | None:
    """Read the latest quick-tunnel URL from the shared cloudflared logfile.

    Returns None if the file is absent, unreadable, or contains no URL yet
    (cloudflared hasn't finished negotiating the tunnel). The result is
    cached for 30 s so a 100-recipient send doesn't re-read the file 100x.
    """
    global _tunnel_cache
    now = time.monotonic()
    cached_at, cached_url = _tunnel_cache
    if cached_url and (now - cached_at) < _TUNNEL_CACHE_TTL_SECONDS:
        return cached_url
    with _tunnel_cache_lock:
        cached_at, cached_url = _tunnel_cache
        if cached_url and (now - cached_at) < _TUNNEL_CACHE_TTL_SECONDS:
            return cached_url
        url: str | None = None
        try:
            if _TUNNEL_LOG_PATH.exists():
                content = _TUNNEL_LOG_PATH.read_text(
                    encoding="utf-8", errors="ignore",
                )
                matches = _TUNNEL_URL_RE.findall(content)
                if matches:
                    url = matches[-1]  # most recent
        except OSError:
            url = None
        _tunnel_cache = (now, url)
        return url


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

    # After a campaign is closed, recipients sometimes click the lure hours
    # later (mobile re-check, came back from lunch, opened a backlog). Within
    # this window after closed_at we keep recording click/submit/open events
    # so the report is complete. After it elapses the phish endpoints serve a
    # friendly "exercise has ended" page (HTTP 410) and stop writing to the DB.
    # Re-opening the campaign (Admin → Campaign → Reopen) starts a fresh
    # closing window the next time it's closed.
    CAMPAIGN_CLOSE_GRACE_HOURS = int(os.environ.get("CAMPAIGN_CLOSE_GRACE_HOURS", "12"))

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
        # 1) Explicit override — set this to your stable hostname for named-tunnel mode
        override = (os.environ.get("PUBLIC_BASE_URL") or "").strip()
        if override:
            return override.rstrip("/")
        # 2) Auto-discover the current quick-tunnel URL from cloudflared's shared logfile
        discovered = _discover_tunnel_base_url()
        if discovered:
            return discovered.rstrip("/")
        # 3) Fallback to fixed PHISH_HOST/PORT/SCHEME (legacy / non-tunnel dev)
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
