# Polish + API decision + deployment-readiness plan

This document answers three questions you've asked, in one place:

1. Do we need an API?
2. What's the shortest path to "deployment-ready"?
3. What's the order of remaining work?

---

## 1. Do we need an API?

**Short answer: yes, but a small one — and not yet.**

The full reasoning:

| Audience | Do they need an API? | Why |
|---|---|---|
| **You as the operator** | No | The web admin UI already does everything: create campaigns, manage groups, see results. An API would duplicate functionality you can already do faster by clicking. |
| **Recipients (staff)** | No | They never talk to CyberSense directly; they click email links that hit the public tracking endpoints. |
| **Internal Audit** | Yes, eventually | They will ask for "give me a CSV of every campaign + every result + the audit log." That's a reporting export, not a full API. |
| **SOC / SIEM** | Yes, eventually | When the org grows, the SOC will want a webhook: "tell me when a Result moves to `reported`." That's a single POST-out, not a full REST surface. |
| **HR / payroll system** | Maybe | If you ever want HR's directory to auto-sync into CyberSense groups, you'd want a small CSV-upload endpoint or a webhook from the HR system. |
| **Other ICT teams / sister companies** | Maybe later | If CyberSense becomes a shared service, the second tenant needs *some* programmatic way in. |

The right approach is **tiered**:

### Tier 1 — Reports / exports (build alongside the new report view)
Read-only, CSV/JSON. Suitable for Internal Audit pulling data.
- `GET /api/v1/campaigns` — list with metrics
- `GET /api/v1/campaigns/<id>/results.csv` — every recipient row for that campaign
- `GET /api/v1/audit_log.csv?from=YYYY-MM-DD&to=YYYY-MM-DD` — operator action log

Auth: API token issued from the admin UI. One token per consumer, revocable, logged in the audit log.

### Tier 2 — Outbound webhooks (build when the SOC asks)
CyberSense pushes events to a configured URL.
- `result.reported` → notify the SOC channel
- `campaign.launched` → notify the on-call mailbox
- `killswitch.engaged` → page everyone

### Tier 3 — Full CRUD (build only if the org grows past one ICT team)
Mirror the admin UI as REST. Significant testing surface; defer until there is a concrete consumer.

**My recommendation for the current programme:** build Tier 1 in parallel with the report view (so the CSV export can be hit programmatically too — same endpoint, different auth). Defer Tier 2 and Tier 3 until there's a named consumer asking for them.

---

## 2. Deployment-ready in 5 steps

Honest assessment of the remaining gap between today's CyberSense and "another ICT team could deploy this":

| # | Gap | Status | Action |
|---|---|---|---|
| 1 | **Basic-auth login** is awful UX — no logout, no first-login flow, password in browser memory | Blocking | Replace with Flask-Login + DB-backed users + forced password change on first login. **Doing this turn.** |
| 2 | **Per-campaign reporting** is a list of states, not a digestible report | Limited | Add a report view (rates, dates, time-to-first-X) + CSV export. **Doing this turn.** |
| 3 | **Single-process scheduler** in Flask — fine for one tenant, fragile if Flask restarts mid-window | Acceptable | Document. Future: separate worker container. |
| 4 | **CSS is inline everywhere** | Cosmetic | Extract to one stylesheet. **Defer until routes stable** (any earlier and the rework cost compounds). |
| 5 | **No operator user guide** | Blocking for handover | Write after the new login is live. **Defer one turn.** |
| 6 | **DPIA still unfilled** | Blocking for first live send | Needs DPO/HR/Legal input — not a coding task. |
| 7 | **Named Cloudflare tunnel** | Optional for self-test, blocking for org-wide | Documented in `docs/08_docker_deploy.md §3`. ~30 min when the look-alike domain is owned. |
| 8 | **No automated tests beyond the smoke test** | Acceptable for v1 | The single smoke test verifies the most-important safety rail (no credentials persisted). Expand later. |

After items 1, 2, 5, 6 land, the app is genuinely deployable by a different ICT team for a different small financial firm.

---

## 3. Order of remaining work — recommended

The sequence below is ordered by **risk-reduction per hour**. Each row unblocks something downstream.

### Phase 1 — Production-blocking (this turn + one more)
1. Real login system — `this turn`
2. Per-campaign report view + CSV export — `this turn`
3. Light header polish (logo slot, current-user display, logout link) — `this turn`
4. Operator user guide — `next turn`
5. DPIA draft (operator + DPO/HR fill it in together) — `next turn`

### Phase 2 — Polish (when bored / when the boss asks for demos)
6. CSS extraction to `static/css/admin.css`
7. Logo file replacing the `<div class="squares">` placeholder
8. Better mobile responsiveness on the admin UI
9. Per-individual coaching email templates ("we noticed you clicked X — here's a 90-second refresher")

### Phase 3 — Integrations (when somebody concrete asks)
10. Tier 1 read-only API (matches the CSV exports we'll already have)
11. IMAP polling for `phishreport@` mailbox (auto-mark `reported`)
12. Outlook "Report Phish" add-in (manifest + admin centre rollout)

### Phase 4 — Scale (when one programme works, before two)
13. Tier 2 webhooks (SOC integration)
14. Move SQLite → Postgres (only when concurrent operators >1)
15. Separate background-worker container (currently in-process)
16. Encrypted-at-rest DB
17. Tier 3 full CRUD API
18. Multi-tenant operator login

### Phase 5 — Done (ship)
19. Hand over to a successor with the operator guide; you keep CyberSense Admin role.

---

## 4. "Something other people can use"

Two interpretations, two paths:

### A. Other operators in your team can use this
You're there once items 1, 2, 4 land. Today, only you have the env-var password; next turn anyone you create a user account for can log in.

### B. Other Zambian ICT teams could deploy this for their own org
You're there once items 1–6 land plus item 7 (named tunnel guide). The Docker setup means another team's deployment is `git clone + cp .env.example .env + docker compose up -d --build`. Their data is isolated from yours by virtue of being on their own host.

Path B is achievable inside ~2 weeks of part-time effort. The single biggest remaining lift after this turn is the operator guide — and that's a writing task, not a coding task.

---

## 5. What this turn delivers, concretely

By the end of this turn you'll be able to:

1. Visit `https://your-tunnel.trycloudflare.com/admin/` and see a real **login form**, not a browser auth dialog.
2. Log in with the default `admin` user (password printed once in the container log on first boot, or read from `ADMIN_PASSWORD` env if set), be forced to change it, and use the app normally thereafter.
3. Click into any campaign and see a **Report** button that produces a printable, single-page report with click rate, submit rate, report rate, time-to-first-click, time-to-first-report, and campaign date stamps.
4. Click **Download CSV** on the report page and get a CSV of every recipient + their full state machine + timestamps + user-agent + IP — ready to hand to Internal Audit.
5. See your username in the top-right corner of every admin page, with a **Sign out** link.

That's the deployment-readiness floor. After this turn the app behaves like a real internal tool, not a developer prototype.
