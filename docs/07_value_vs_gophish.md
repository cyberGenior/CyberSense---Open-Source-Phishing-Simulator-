# CyberSense vs Gophish — what we do differently and why

Gophish is excellent. It is also a *tool*: a piece of infrastructure for sending
emails with tracking. Everything beyond the act of sending — the authorisation,
the governance, the behavioural analysis, the protection of those being tested
— is left to the operator.

CyberSense is built as an **awareness programme**, not a phishing tool. That
single sentence drives every design decision below.

---

## 1. Conceptual differences (operation and approach)

| Dimension | Gophish (the tool) | CyberSense (the programme) |
|---|---|---|
| **Primary unit of work** | A *campaign* (sends + clicks) | A *person* (cumulative behaviour over time) |
| **Default safety on credential capture** | Operator decides (forms can store values) | Hard-wired off; smoke test asserts canary password never persists |
| **Authorisation workflow** | None — operator's responsibility | Pre-launch checklist gates the Launch button; signed memo per programme; audit log captures every operator action |
| **Opt-out handling** | Manual edits to the group | HR-supplied list scrubbed at launch; per-target `excluded` flag with audit trail |
| **Public shaming risk** | Per-recipient names exposed by default in reports | Aggregate by department by default; individual data role-gated to ICT + line manager only after 3 fails |
| **Training delivery** | "Page after click" is up to the operator | Learning landing pages required; sample library covers credential, attachment, treaty, MD impersonation, role-specific |
| **Compliance posture** | Generic | Zambian Cyber Security and Cyber Crimes Act 2021 + Data Protection Act 2021 + PIA ICT Risk Return aware |
| **Industry voice** | Generic templates | Reinsurance/insurance vocabulary in templates — treaty slips, cession statements, broker bordereaux |
| **Deployment** | Compile/run binary; operator configures TLS/DNS | Single `docker compose up` brings up app + Cloudflare tunnel + tracking endpoint |
| **Repeat-clicker visibility** | Per-campaign result tables | Per-person trajectory across all campaigns; risk score |
| **Localisation** | English only | Bemba / Nyanja translations roadmapped for learning pages |

The fundamental difference is the **unit of analysis**. Gophish answers
"how did this campaign go?" CyberSense answers "how is each person doing
over time?" — which is the question executive management and the regulator
actually ask.

---

## 2. Concrete differentiators — already built

These are live in the codebase today. Each one is a deliberate departure from
the standard Gophish pattern:

| Feature | What it does | Where in code |
|---|---|---|
| **No-credential-capture safety rail** | Submitted form values discarded server-side; only the *event* persists | [blueprints/phish.py:submit()](cybersense/blueprints/phish.py); verified by [tests/test_smoke.py](tests/test_smoke.py) |
| **Authorisation memo + scope doc** | Signed-before-launch governance artefacts that map to PIA / DPA / CSCC | [docs/01_authorization_memo.md](docs/01_authorization_memo.md), [docs/02_scope_and_operations.md](docs/02_scope_and_operations.md) |
| **Kill switch** | One CLI command stops all sends and returns 410 on every phish endpoint | `flask --app cybersense.app:create_app killswitch on` |
| **Audit log** | Append-only log of every operator action (creates, edits, launches, deletes) | `AuditLog` model; `_audit()` helper |
| **Staggered sends** | Per-recipient randomised `scheduled_at` within a configurable window — colleagues in the same room don't see lures at the same moment | [scheduler.py](cybersense/scheduler.py) `materialize_results()` |
| **Background worker** | APScheduler drains pending sends every 20s — operator doesn't block on launch | [app.py](cybersense/app.py) `_start_background_scheduler()` |
| **Follow-up workflow** | One click on a closed/running campaign → new group of non-clickers → pre-filled new-campaign form. Tests round-2 urgency susceptibility | `/admin/campaigns/<id>/followup` |
| **Reference-blocked deletes** | Templates / landings / groups / sending profiles can't be deleted while any campaign references them — historical data preserved | `delete_template`, `delete_landing_page`, etc. |
| **Per-recipient orphan handling** | When a target is later removed from the directory, historical Result rows show "(target removed)" instead of 500-ing | `campaign_detail` view |
| **Reinsurance-flavoured templates** | Treaty slip lures, cession statement IBAN-changes, board-pack pre-reads, MD salary review with display-name impersonation | `cybersense/templates/phish/` |
| **Cloudflare tunnel-first deployment** | Public tracking URL without configuring DNS, TLS, or port forwarding | docker-compose `cloudflared` service |
| **DPA-aligned retention model** | Per-individual data on a 12-month retention boundary; aggregate trend data 5 years | scope doc §5 |

---

## 3. Differentiators on the roadmap (with priority)

Items the operator can build incrementally. Listed in order of value-per-effort
for a small reinsurance firm:

### Tier 1 — finish before going org-wide

1. **People view (per-person risk score across campaigns)** — listing every unique target, their cumulative click / submit / report history, and a composite risk score. Lets the Head of ICT see "who needs a 1:1" at a glance. **Built in this round.**
2. **Pre-launch checklist gate** — before the Launch button activates, the operator must tick: authorisation memo signed (`yes / no`), HR opt-out list applied (`yes / no`), SOC notified (`yes / no`), kill-switch reachable (`yes / no`). The checklist is recorded in the audit log.
3. **Phish-report IMAP polling** — log into `phishreport@example.com` every 60s, parse forwarded simulated mail, auto-mark the corresponding Result as `reported`. Today this state is only available via the `/r/<rid>` beacon link.
4. **Department / role aggregate reports (PDF)** — quarterly export for Exec Management with the org-wide trend, department-level breakdown, and zero individual names.

### Tier 2 — once Tier 1 is live

5. **Outlook "Report Phish" add-in** — single button in Outlook that forwards the email + headers to `phishreport@example.com` and tags it as a user report. Removes the friction step.
6. **Adaptive lure selection** — automatic rotation so the same recipient doesn't see the same theme twice in a row. Prevents pattern-matching.
7. **Just-in-time micro-training** — when a recipient clicks a lure, the landing page shows a 60–90 second video (specific to the lure type) *before* the red-flags page. Increases the chance the lesson sticks.
8. **Reply-bait support** — BEC simulations where the metric is whether the recipient *replied* to "Hi, are you at your desk?" Currently CyberSense measures click and submit only; reply requires IMAP-based detection.
9. **MFA-fatigue simulation** — testing whether users approve unexpected MFA prompts. Requires integration with Microsoft Graph; significant compliance work.

### Tier 3 — institution-grade

10. **SOC integration** — webhook to Teams / Slack when any Result moves to `reported` — clearly tagged "simulation" so a real attack stays distinguishable.
11. **Multi-tenant** — one CyberSense instance running awareness programmes for multiple {your organisation} subsidiaries / sister companies with strict isolation.
12. **Encrypted-at-rest SQLite** — for the audit log + per-recipient data.
13. **Local-language landing pages** — Bemba / Nyanja learning content for non-English-comfortable staff.
14. **Regulator-format reporting** — pre-filled PIA ICT Risk Return numbers.
15. **Bring-your-own-IdP login for operators** — Microsoft Entra ID OIDC instead of basic auth on the admin UI.

---

## 4. The "industry voice" advantage

Generic phishing tools ship templates from US/UK markets — "Bank of America security alert", "DocuSign envelope expired", "Adobe shared a file". Staff in Zambia have never received those in their working lives — they pattern-match those as foreign-junk-mail without thinking.

CyberSense's template library is written in the vocabulary {your organisation} staff
*do* encounter daily:

- A broker calling a treaty slip "revised" and asking for review by EOD
- An IBAN change buried in a cession statement
- A "salary review" from a name that looks like the MD's
- A confidential Board pre-read on restructuring
- A vendor escalating an overdue invoice

These mirror real attacks against Zambian financial institutions. The training
data that results is statistically meaningful in your environment in a way
that generic templates are not.

---

## 5. The single most important differentiator

CyberSense was designed by someone in your role, for your company, with your
threat model in mind, under your regulatory regime, with the explicit
constraint that **no credentials are ever stored**. It is not a generic tool
configured for {your organisation}; it is {your organisation}'s tool from line one.

When (not if) Internal Audit reviews the programme, that distinction is the
difference between a half-day audit and a six-week investigation.
