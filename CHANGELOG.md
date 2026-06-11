# Changelog

All notable changes to this project will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
and the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

---

## [Unreleased]

### Added
- Open-source release preparation: LICENSE (AGPL-3.0-or-later), README,
  CONTRIBUTING, SECURITY, this CHANGELOG, GitHub issue & PR templates,
  open-core boundary documentation.
- Full GNU AGPL-3.0 licence text installed into `LICENSE` (replacing the
  placeholder notice) with the CyberSense Zambia copyright/attribution and
  dual-licensing header on top.
- `AUTHORS` file naming CyberSense Zambia and the initial maintainer.
- Round-2 "primed-audience" content set — four phishing email templates
  (H1 close variance, Board risk paper, broker treaty query / BEC, CFO audit
  queries) and two landing pages (document review credential lure, broker
  collaboration click-only), all generic/own-org themed with the
  no-third-party-brand and no-credential-storage rails intact.
- `docs/14_open_core_split.md` — explicit list of what's in the open core
  vs the commercial premium tier.
- `DISCLAIMER.md` — controlled-environment / internal-use-only / no-liability
  statement, with explicit references to the Republic of Zambia's
  Cyber Security and Cyber Crimes Act No. 2 of 2021.
- Persistent disclaimer banner visible on every admin page.
- Disclaimer notice on the login page.
- Publishing-entity attribution: **CyberSense Zambia** (initial
  maintainer: Julius Mwashibulukwa).
- Minimal GitHub Actions CI workflow running the smoke test on push / PR.

### Changed
- Repository home updated to the public GitHub URL across README,
  CONTRIBUTING, SECURITY, LICENSE and the login-page disclaimer link.

### Removed
- Dead `_basic_auth_required` alias and its now-unused `wraps` import;
  all admin routes call `@login_required` directly and the module
  docstring no longer claims Basic Auth.

---

## [0.1.0-pre-alpha] — 2026-05-21

First publishable state. The core application works end-to-end and has
been in single-tenant use at one Zambian reinsurance firm.

### Features
- Flask-based campaign engine with APScheduler background worker
- Per-recipient staggered sending across a configurable window
- Click-only and credential-style landing pages
- Per-campaign report view + CSV export for Internal Audit
- People view: per-recipient risk score across all campaigns
- Follow-up workflow: one-click from a closed campaign to a new group
  of non-clickers, with form pre-fill
- In-app docs viewer rendering markdown from `docs/`
- Audit log of every operator action
- Kill switch CLI command
- Docker + Cloudflare Tunnel deployment (quick-tunnel + named-tunnel modes)
- `flask backup-db` / `restore-db` / `list-backups` commands with
  host-mounted backup destination

### Security
- Flask-Login replaces basic auth on all admin endpoints
- Forced first-login password change for the default admin user
- Default-admin password auto-generated on first boot and printed once
  to the container log
- Scrypt password hashing (via Werkzeug)
- CSRF protection on every admin POST form; phish blueprint exempted
- `Secure`/`HttpOnly`/`SameSite=Lax` session cookie flags
- Loud warning when `SECRET_KEY` env var is missing
- 404 / 403 / 500 error handlers — no traceback leakage
- `/healthz` endpoint that exercises the database
- Non-root Docker runtime (UID 10001), `tini` PID 1, multi-stage build
- Architectural safety rail: submitted form values are discarded;
  only field NAMES and the boolean "submitted" event are persisted —
  verified by automated smoke test (`tests/test_smoke.py`)

### Governance
- Authorisation memo template (`docs/01_authorization_memo.md`)
- Scope and operations document (`docs/02_scope_and_operations.md`)
- DPIA scaffold aligned with Zambian Data Protection Act 2021
  (`docs/03_dpia.md`)
- Staff handbook paragraph (`docs/04_staff_notice.md`)
- Operator user guide (`docs/10_operator_guide.md`)
- Template + landing page authoring guide (`docs/11_authoring_guide.md`)
- Backup / restore operational playbook (`docs/12_backup_restore.md`)

### Known issues
- Documentation references `{your organisation}` in many places — these will be
  parameterised in Phase 1 of the multi-tenant work (see
  `docs/13_saas_roadmap.md`)
- Several call sites use the deprecated `datetime.utcnow()`; planned
  cleanup (all are consistent naive-UTC, so behaviour is unaffected)
- Quick-tunnel mode in `docker-compose.yml` rotates the URL on every
  cloudflared restart; switch to named-tunnel mode for stable URLs
- Only one automated test exists (the smoke test); more coverage planned

### Lessons learned
- A `docker compose down -v` issued during a deployment wiped the data
  volume. The backup mechanism added in this release is the direct
  response — see `docs/12_backup_restore.md` for the procedure that
  prevents recurrence.
