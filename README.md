# CyberSense

> **Self-hosted phishing-awareness and security-training platform.**
> Run realistic phishing simulations against your own staff, see who
> would click, and turn every click into a teaching moment — without
> ever storing a single password.

> ⚠ **READ FIRST — [DISCLAIMER](DISCLAIMER.md):** CyberSense is provided
> for **internal awareness training in a controlled environment**,
> against staff your organisation has authorised you in writing to test.
> Use outside that scope is unlawful in most jurisdictions and
> specifically prohibited under the Republic of Zambia's
> Cyber Security and Cyber Crimes Act No. 2 of 2021 (ss.65, 66, 70, 76,
> 78). **CyberSense Zambia and the contributors accept no liability
> for use outside the scope set in the [DISCLAIMER](DISCLAIMER.md).**

[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Made with Python](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/docker-ready-brightgreen.svg)](docker-compose.yml)
[![Status](https://img.shields.io/badge/status-pre--alpha-orange.svg)]()

---

## What it does

CyberSense lets a small ICT team run a credible internal awareness programme
without buying enterprise security-training software:

- **Send simulated phishing emails** to your own staff from look-alike
  domains you control
- **Track who opens, clicks, submits or reports** — and at what time
- **Teach in the moment** — every click leads to a learning page that
  explains the red flags they missed
- **Never store credentials** — the application discards form values
  server-side; only the *event* of submission is recorded (verified by an
  automated test)
- **Per-recipient stagger** — a 60-minute send window means colleagues in
  the same room don't see the same lure at the same time
- **Per-person risk scoring** across all campaigns over time — the
  question Gophish doesn't answer well
- **Audit log + kill switch + opt-out integration** — built for an actual
  governance and HR conversation, not just sending mail

---

## Why this exists

Most phishing-simulation tools are either:

- Enterprise SaaS at thousands of dollars a year (KnowBe4, Proofpoint), or
- Open-source frameworks that leave all the governance to the operator
  (Gophish)

CyberSense was built for the middle: a small ICT team at a regulated firm
who wants to run awareness training under a real authorisation memo,
respect data-protection law, and have an inspector-friendly audit trail
out of the box.

The first user was an ICT Assistant at a Zambian reinsurance firm. The
governance documents in `docs/` are real templates from that deployment.

---

## Quick start — Docker

```bash
git clone https://github.com/cyberGenior/CyberSense---Open-Source-Phishing-Simulator-.git
cd CyberSense---Open-Source-Phishing-Simulator-
cp .env.example .env
# edit .env — set SECRET_KEY and ADMIN_PASSWORD at minimum
docker compose up -d --build
docker compose logs cloudflared    # copy the trycloudflare.com URL
# put that URL into .env's PHISH_HOST, then:
docker compose restart cybersense
```

Sign in at `https://<your-tunnel>.trycloudflare.com/admin/login` with the
default password printed in the cybersense container log on first boot.
You'll be forced to change it on first login.

Full deployment guide (with named-tunnel mode for stable URLs): see
[docs/08_docker_deploy.md](docs/08_docker_deploy.md).

---

## Open core — what's free and what's paid

| Tier | What you get | How |
|---|---|---|
| **Open source core** (this repo) | Single-tenant operation, the campaign engine, Docker deploy, Cloudflare tunnel, sample templates, governance docs, full audit log | Free, AGPL-3.0-or-later, self-host |
| **Premium add-ons** | Multi-tenant SaaS hosting, SSO/SAML, MFA on admin UI, scheduled PDF reports, industry-specific template packs, Outlook "Report Phish" add-in, IMAP integration, priority support | Commercial licence, contact maintainers |

Details: [docs/14_open_core_split.md](docs/14_open_core_split.md).

If you only need the core and want to self-host, you never need to talk
to us. The repo is complete and runs on its own.

---

## Documentation

All documentation lives in [`docs/`](docs/) and is rendered inside the
running app at `/admin/docs` — sign in and click *Docs* in the nav.

Highlights:

- [Operator user guide](docs/10_operator_guide.md) — how to actually run the programme day-to-day
- [Authoring guide](docs/11_authoring_guide.md) — how to write your own email templates and landing pages
- [Authorisation memo template](docs/01_authorization_memo.md) — sign-off paperwork for management/HR/DPO
- [Scope and operations doc](docs/02_scope_and_operations.md) — the operational guard-rails
- [DPIA template](docs/03_dpia.md) — Data Protection Impact Assessment (Zambian DPA-aligned; customisable)
- [Staff notice paragraph](docs/04_staff_notice.md) — for your staff handbook
- [SMTP setup](docs/05_smtp_setup.md) — M365 / Google Workspace / AWS SES configuration
- [Per-role campaigns playbook](docs/06_per_role_campaigns.md) — yearly cadence + stagger timing
- [Docker deploy](docs/08_docker_deploy.md) — quick-tunnel and named-tunnel modes
- [Backup + restore](docs/12_backup_restore.md) — and the *one command you must never run*

---

## Architecture in one diagram

```
                          Recipient's browser
                                 │ click
                                 ▼
       Cloudflare tunnel  ◄──── HTTPS at the edge
                │
                ▼
       Docker host
       │
       ├── cybersense container (Flask + Gunicorn + APScheduler)
       │     │
       │     ▼
       │   instance/cybersense.sqlite  ──► backups/ (host-mounted)
       │
       └── cloudflared sidecar
```

- **Single process** for the app; APScheduler runs in-process and drains
  pending sends every 20 seconds
- **SQLite** stores everything; backups are taken with the online-backup
  API to a host-mounted folder that survives volume wipes
- **Non-root container** (UID 10001), `tini` as PID 1, multi-stage build
- **CSRF protection** on every admin POST; phish-endpoint blueprint is
  CSRF-exempt because recipients are unauthenticated by design
- **Session cookies** ship with `Secure; HttpOnly; SameSite=Lax`

---

## Security

If you find a security issue, please **do not** open a public GitHub issue.
See [SECURITY.md](SECURITY.md) for the responsible-disclosure process.

The architectural commitment that **no credentials submitted to simulated
forms are ever stored** is enforced in code and verified by an automated
smoke test ([tests/test_smoke.py](tests/test_smoke.py)). If you find a
case where it doesn't hold, please report it via the responsible-disclosure
channel.

---

## Contributing

Pull requests welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before
opening one — it covers the design rules (especially the no-credential-
capture rail), the test you must keep green, and the scope boundaries we
do not accept changes to (no third-party brand impersonation, no
credential-value capture).

---

## License

Licensed under the **GNU Affero General Public License v3.0 or later**
([LICENSE](LICENSE)).

If the AGPL's source-sharing obligation is incompatible with your
organisation's policy, a commercial licence is available — contact:

- **CyberSense Zambia**
- **Initial maintainer:** Julius Mwashibulukwa
- **Email:** juliusmwashibulukwa12@gmail.com

See [DISCLAIMER.md](DISCLAIMER.md) for the use restrictions and the
no-liability statement that apply to every download of this software.

---

## Status

Pre-alpha. The core works and is in use at one Zambian reinsurance firm.
The multi-tenant SaaS layer is on the roadmap — see
[docs/13_saas_roadmap.md](docs/13_saas_roadmap.md).

The honest deployment-readiness scorecard is at the bottom of
[docs/09_polish_and_api_plan.md](docs/09_polish_and_api_plan.md).
