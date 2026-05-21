# Operator user guide — running CyberSense in practice

This is the handbook for the person operating CyberSense day-to-day. Read it
through once before your first live campaign; thereafter you'll mostly need
sections 4 (running a campaign), 6 (reading reports), and 9 (handing over).

If you're reading this for the first time as the ICT Assistant who built
this, it's also your handover template — the person taking over your role
should be able to operate the programme from this document alone.

---

## 1. Who this is for, and who it isn't for

| Role | What this doc covers for you |
|---|---|
| **Programme Operator** (you) | Everything below |
| **Head of ICT** | Sections 1, 2, 9 (governance overview, sign-offs, KPIs to ask about quarterly) |
| **Head of HR** | Section 7 (opt-out workflow and coaching pathway) |
| **Internal Audit** | Sections 2 (governance trail), 6 (reports), 8 (audit log access) |
| **Anyone in the company** | Don't read this. Read the staff handbook paragraph (`docs/04_staff_notice.md`) instead |

This guide does NOT cover writing new Python code or modifying the application
itself. For that, see the developer docs (every file under `cybersense/` is
commented). It assumes the application is already deployed and reachable.

---

## 2. Before the first campaign — the governance pre-flight

You cannot legally or safely run a single live campaign until all four of
these are true. None of them are coding tasks — they're paperwork and a
conversation.

| Item | Document | Who signs | Done? |
|---|---|---|---|
| Authorisation memo signed | [docs/01_authorization_memo.md](01_authorization_memo.md) | MD + Head of ICT + Head of HR + DPO + Internal Audit (noted) |   |
| Scope and operations doc agreed | [docs/02_scope_and_operations.md](02_scope_and_operations.md) | Head of ICT |   |
| DPIA completed | [docs/03_dpia.md](03_dpia.md) | DPO + Head of ICT |   |
| Staff handbook paragraph added | [docs/04_staff_notice.md](04_staff_notice.md) | Head of HR (publishes via usual channel) |   |

These four together establish that:
- Senior management approved the programme
- HR knows about it and can field staff questions
- The DPO has assessed and accepted the data-protection risk
- Staff have been told (in general terms) that simulations happen

**Do not skip these.** Without them, a single complaint from a stressed staff
member becomes a misconduct investigation against you personally — not against
the programme.

---

## 3. The mental model — five things, in this order

CyberSense organises everything around five concepts. Build them in this
order; nothing later depends on something earlier that doesn't exist yet.

```
   1. Sending profile       (how mail goes out — SMTP relay credentials)
              │
              ▼
   2. Group                 (who receives the mail — your recipient list)
              │
              ▼
   3. Email template        (what the lure looks like — the phishing message)
              │
              ▼
   4. Landing page          (where clickers land — the fake site + teaching moment)
              │
              ▼
   5. Campaign              (combines the four above + launch time + send window)
```

Each one has its own admin page (`Sending profiles`, `Groups & targets`,
`Templates`, `Landing pages`, `New campaign`). You can build 1–4 once and
reuse them across many campaigns; you build a new campaign every month.

---

## 4. Running a campaign — the full ritual

### 4.1 Sign in and complete first-time setup

First time only — on a brand-new deployment, the container log contains a
one-time admin password:

```
DEFAULT ADMIN USER CREATED
  username: admin
  password: <16 random characters>
```

1. Open the admin URL (your tunnel URL, e.g. `https://....trycloudflare.com/admin/login`).
2. Sign in with `admin` and the password from the log.
3. You'll be forced to change the password before doing anything else.
4. Set a real password — minimum 10 characters, something you haven't used elsewhere.
5. After change, you land on the dashboard.

### 4.2 Configure a Sending profile (real SMTP)

**Admin → Sending profiles → New sending profile.**

For {your organisation} using Microsoft 365, the cleanest pattern is a dedicated
shared mailbox on a look-alike domain (e.g. `awareness@your-org-portal.example.com`),
authenticated as itself with an App Password. See
[docs/05_smtp_setup.md](05_smtp_setup.md) for the M365 admin steps and the
two alternative paths (Google Workspace, Amazon SES).

Fill the form:

| Field | What to enter |
|---|---|
| Profile name | A label for your reference, e.g. `M365 — awareness mailbox` |
| From address | What recipients see, e.g. `"IT Service Desk" <ict-helpdesk@your-org-portal.example.com>` (RFC 5322 — display name in quotes, address in angle brackets) |
| SMTP host | `smtp.office365.com` (M365), `smtp.gmail.com` (Workspace), `email-smtp.<region>.amazonaws.com` (SES) |
| SMTP port | `587` |
| STARTTLS | ✓ |
| SMTP username | The authenticating account (often the same as the From address for the M365 shared-mailbox pattern) |
| SMTP password | App Password from the mailbox owner — NOT the user's normal login password |

**Send test** before saving anywhere else. Use your own real mailbox. If
the test fails, fix it before going further — every campaign depends on
this profile working. The most common errors and their fixes are at the
bottom of `docs/05_smtp_setup.md`.

### 4.3 Build a Group (the recipient list)

**Admin → Groups & targets → New group.**

For your first campaign, build a **pilot group of just yourself**. Later you
can build role-based groups (Accountants, Underwriters, Heads & Management,
All staff) per the playbook in
[docs/06_per_role_campaigns.md](06_per_role_campaigns.md).

Bulk-add format in the textarea — one per line:

```
email,First,Last,Department,Position
julius.mwanza@example.com,Julius,Mwanza,ICT,Engineer
sarah.banda@example.com,Sarah,Banda,Finance,CFO
```

After save, you can mark individuals as **Excluded** (HR opt-out list) without
deleting them. Excluded targets are skipped at launch but their history is
preserved.

### 4.4 Pick or write the email Template

**Admin → Templates.**

CyberSense ships with nine templates covering the common patterns
(see `cybersense/templates/phish/`). For your first campaign use one of the
seeded ones — don't write your own until you've shipped at least one cycle.

| If you want to test… | Use template |
|---|---|
| Will staff click an IT urgency message? | `01 Password Expiry` |
| Will staff click on a "personal" salary attachment? | `02 HR Salary Notice` |
| Can UW/Claims spot a fake broker? | `03 Updated Treaty Slip` |
| Can Finance spot a vendor bank-detail change? | `04 Accountant Vendor Invoice` |
| Can UW/Claims spot a treaty IBAN change? | `05 Underwriter Cession Statement` |
| Can Heads & Management resist a "confidential" lure? | `06 Manager Board Pack` |
| Can ALL staff resist an MD-from-look-alike-domain lure? | `07 MD Salary Review (universal)` |
| The follow-up high-pressure round 2 of the MD lure | `08 MD Salary Review — follow-up` |

Before you launch any campaign, **always click Preview** on the template.
You'll see exactly what staff will receive with sample data merged in. If
anything looks wrong (broken layout, unreplaced `{{ FirstName }}` placeholders,
missing link button), fix it first.

### 4.5 Pick or write the Landing page

**Admin → Landing pages.**

Same rule — start with a seeded one.

| If your template asks for a password | If it doesn't |
|---|---|
| `04 M365 Sign-in — Learning` (fake M365 page → teaching moment) | `02 Attachment — Learning` (click-only → teaching moment) |
| `01 Credential — Learning` (generic login form → teaching moment) | `03 Treaty — Learning` (click-only, treaty-flavoured) |

The landing page **always** has a teaching moment built in — staff who fall
for the lure must see why they fell for it before they leave the page. That
is the entire point of running this programme.

**No landing page CyberSense ships stores the password value.** This is a
hard architectural rule. If you write your own landing page with a form,
the backend still discards values — but never write a custom landing that
asks for a password you intend to log. Re-read
[docs/04_staff_notice.md](04_staff_notice.md) — {your organisation}'s promise to
staff is that nothing they type is recorded.

### 4.6 Create the Campaign

**Admin → New campaign.**

| Field | What to enter |
|---|---|
| Name | Date-stamped, e.g. `2026-06 Accountants — Vendor invoice pilot` |
| Email template | One of the above |
| Landing page | One of the above |
| Group | Your target group |
| Sending profile | Your tested M365/SES profile |
| Launch at | Leave blank for "now", or pick a future UTC datetime |
| Send window | **60–120 min** for a small workspace so colleagues don't compare in real time. `0` = all at once |

Click **Create**. You land on the campaign detail page with the campaign in
`draft` status.

### 4.7 Final pre-flight (do this every time, no exceptions)

Before you click **Launch**, walk this list:

```
[ ] Authorisation memo for this specific campaign signed by Head of ICT
[ ] HR has confirmed the current opt-out list and you've ticked Excluded for any of them
[ ] SOC / on-call ICT contact has been notified that simulated phish is going out
    in the next launch window
[ ] Your kill-switch is reachable from your phone (the docker exec command)
[ ] You've previewed the email template AND the landing page (both states)
[ ] You've sent a test email to yourself from the sending profile within the
    last 24 hours
[ ] If using the MD-impersonation template, the MD has written consent for
    THIS campaign
```

If any of these are not done, do not launch. The cost of waiting an hour is
nothing; the cost of a bad campaign is the entire programme's credibility.

### 4.8 Launch

Click **Launch campaign**.

- For window = 0, sends fire immediately and the campaign goes to `running`.
- For window > 0, Result rows are created with `status=pending` and randomised `scheduled_at`. The background worker fires them as they come due. The campaign still flips to `running`; the pending count drains over the window.

After clicking Launch, watch the campaign detail page for 5 minutes:
- Sent count should start ticking up
- Open events should follow once people read the mail (M365 auto-loads remote images for trusted senders; in some configurations open detection is unreliable)
- Click events follow when staff click the lure button

### 4.9 Engaging the kill switch

If something goes wrong mid-campaign — a real incident is in progress, the
MD calls demanding it stop, anything — kill it:

```powershell
docker compose exec cybersense flask killswitch on
```

This immediately:
- Stops the background worker from sending any more queued items
- Returns HTTP 410 on every tracking endpoint (so clicks from already-sent emails don't reach the dashboard)
- Logs the action to the audit log

To release:

```powershell
docker compose exec cybersense flask killswitch off
```

You can also engage by setting `KILLSWITCH=1` in `.env` and restarting the
container.

---

## 5. During the campaign — what to monitor

### 5.1 The campaign detail page

`/admin/campaigns/<id>` shows live:

- Status (`running` while sends + clicks are happening; `closed` when you've manually closed)
- Counts for each state (`pending`, `sent`, `opened`, `clicked`, `submitted`, `reported`)
- Per-recipient timeline

### 5.2 The phish-report mailbox

Watch `phishreport@example.com` (or whichever mailbox you configured) for
staff forwards. Manual today; auto-polling is on the Tier 1 roadmap.

For every forward:
1. Confirm it's a CyberSense simulation (header `X-CyberSense-Simulation: true` confirms)
2. Reply to the staff member: *"Thanks — that was a {your organisation} simulation. You did the right thing by reporting it. No further action needed."*
3. Optionally credit them in the audit log: edit the corresponding Result and mark `reported_at` (no UI for this yet; do it via `flask shell` if you must).

### 5.3 Closing the campaign

After 72 hours from launch, close it manually:

**Campaign detail → Close campaign** (red button).

Closing freezes the result set. The campaign moves to `closed` status with a
`closed_at` timestamp on the report.

---

## 6. After the campaign — reporting and coaching

### 6.1 The Report view

**Campaign detail → View report.**

A single-page printable report with:

- **Campaign metadata**: name, status, created/launched/closed dates, send window, template, landing, group, sender
- **Headline metrics**: delivered, open rate, click rate, submit rate, report rate
- **Response timing**: first-click time, first-submit time, first-report time, and time-to-first-X
- **Department breakdown**: per-department rates with no individual names

**This is the view you share with management.** Department breakdown only;
no names. Use the **Print / Save as PDF** button to capture it for the
quarterly Exec pack.

### 6.2 The CSV export

**Report page → Download CSV.**

One row per recipient with every timestamp, IP, user-agent, status. This is
the Internal Audit file. Save it to the programme's secure folder under a
date-named subdirectory. Keep for 12 months per the retention policy.

### 6.3 The People view (per-individual coaching)

**Admin → People.**

This is the single most important screen for the programme. It aggregates
every campaign each person has ever been in and shows their composite risk
score, sorted high-to-low.

**Coaching protocol:**

| Score | Action |
|---|---|
| `high` (≥ 6) and 3+ failures in the last 12 months | Schedule a private, supportive 1:1 with the staff member and their line manager. Frame as "we noticed you're seeing more of these than most — here's how to spot them." Not disciplinary. Never. |
| `medium` (3–5) | No 1:1. Maybe a targeted refresher email after the next cycle. |
| `low` (1–2) | Watch over time — sometimes one click in 12 months is just a bad day. |
| `none` or negative | If they're reporting more than they're clicking, recognise them — names quietly to the Head of ICT as champions. |

**Do not share the People view outside ICT + the named person's line manager
after 3 fails.** It's why the page has the red confidentiality banner.

### 6.4 The follow-up workflow

After 30–60 minutes — or after closing the original campaign — you can
target the non-clickers with a pressure follow-up.

**Campaign detail → "Follow up with N non-clickers →"** (orange button).

This:
1. Builds a new group named `Follow-up: <original campaign name>` containing the people who got the mail but didn't click
2. Redirects you to the new-campaign form with the landing page and sending profile pre-filled
3. Suggests template `08 MD Salary Review — follow-up` (the pressure variant)

Set send window to 20 min (tighter — urgency is in the message). Launch.
The data delta between the two campaigns is your urgency-vulnerability
metric, which is the closest you'll get to a BEC-readiness number.

---

## 7. The HR opt-out workflow

Before every campaign:

1. Email the Head of HR: *"I'm launching `<campaign name>` at `<UTC time>`. Please confirm the current opt-out list (staff on bereavement / medical / maternity leave / disciplinary process)."*
2. HR replies with names.
3. In **Groups & targets**, find each named person and click **Exclude**. (Don't delete — preserves history.)
4. Launch.

After the campaign, HR receives the aggregate department report. No
per-individual data goes to HR by default — except names of staff who
crossed the 3-fail threshold, by direct phone call from the Head of ICT,
who then organises the supportive coaching session jointly with the line
manager.

---

## 8. The audit log

`AuditLog` table records every operator action. Today, there's no UI; access
via shell when Internal Audit asks:

```powershell
docker compose exec cybersense flask shell
# >>> from cybersense.models import AuditLog
# >>> for a in AuditLog.query.order_by(AuditLog.at.desc()).limit(50):
# ...     print(a.at, a.actor, a.action, a.detail)
```

Or via SQL:

```powershell
docker compose exec cybersense sqlite3 /app/instance/cybersense.sqlite \
  "SELECT at, actor, action, detail FROM audit_log ORDER BY at DESC LIMIT 100"
```

A UI page for the audit log is on the Phase 2 polish list.

---

## 9. Handing over to a successor

You are the only operator today. When you move on, this is the handover ritual:

1. **Send this document to your successor** and walk them through it over a screen-share.
2. **Create a user account for them**:

   ```powershell
   docker compose exec cybersense flask shell
   # >>> from cybersense.models import db, User
   # >>> u = User(username="new.operator", role="admin", must_change_password=True)
   # >>> u.set_password("temp-password-they-change-immediately")
   # >>> u.must_change_password = True
   # >>> db.session.add(u); db.session.commit()
   ```

   Give them the temp password verbally, not in writing.

3. **Walk them through one live campaign cycle** with you in the room.
4. **Once they've run a clean cycle**, deactivate your own account (do not
   delete — preserves audit log integrity):

   ```powershell
   # >>> u = User.query.filter_by(username="your.username").first()
   # >>> u.active = False
   # >>> db.session.commit()
   ```

5. **Notify** the Head of ICT, Head of HR, and Internal Audit by email that
   operator handover is complete on `<date>` and `<new operator>` is the
   programme contact going forward.

The DB volume `cybersense_data` carries every campaign you've ever run.
Your successor inherits the full history.

---

## 10. Common problems

| Problem | Likely cause | Fix |
|---|---|---|
| Campaign launched but 0 sent | SMTP profile auth failing | Send test from `/admin/sending_profiles` |
| Sent but no opens | Outlook image-loading off at the recipient | Normal for many tenants — open detection is best-effort |
| Sent but click counts stuck at 0 | Lure URL points at a dead host | Check `PHISH_HOST` in `.env` matches the live tunnel URL |
| Lure URL points at `127.0.0.1...` in the email | `.env` not updated after tunnel rotated | Update `.env`, `docker compose restart cybersense` |
| Internal server error on campaign detail | Orphan results (target deleted) | Already handled — refresh once |
| Login form rejects credentials I just set | Browser auth cache | Use a private window, sign in fresh |
| "Cannot delete template — referenced by N campaigns" | Reference-blocking working correctly | Delete those campaigns first if you really want to remove |
| Tunnel URL keeps rotating between days | Using quick-tunnel mode | Switch to named-tunnel mode — see `docs/08_docker_deploy.md §3` |

---

## 11. Frequency and intensity — recommended cadence

| Cadence | What |
|---|---|
| **Monthly** | One campaign per month. See yearly plan in `docs/06_per_role_campaigns.md`. |
| **Quarterly** | Aggregate report to Exec Management + Risk Committee. Department breakdown only. |
| **Annually** | Internal Audit review of the audit log + retention purge of per-individual data older than 12 months. |
| **Annually** | Re-sign the authorisation memo. The programme is not authorised forever — it's renewed. |
| **Every campaign** | Pre-launch ritual in §4.7. Every single time. No exceptions for "small" campaigns. |

---

## 12. The single most important rule

> **No campaign goes live without all four governance documents signed
> (memo, scope, DPIA, staff notice) AND a successful test send to your own
> mailbox in the last 24 hours.**

If you internalise nothing else from this document, internalise that.

---

## 13. The one command you must never run

> **NEVER** run `docker compose down -v`.

The `-v` flag deletes named volumes — including `cybersense_data`, where
the live SQLite file holding every campaign and every result is stored.
Running it without a fresh backup means permanent, unrecoverable data loss.

Safe variants:

| Command | What it does |
|---|---|
| `docker compose restart` | Rolling restart, no data touched |
| `docker compose stop` | Stops containers, volume preserved |
| `docker compose down` | Removes containers, volume preserved |
| `docker compose down -v` | **DELETES THE DATABASE.** Don't. |

If you genuinely need to wipe and rebuild (rare — testing a fresh deploy),
take a backup first:

```powershell
docker compose exec cybersense flask backup-db
docker compose down -v   # only AFTER the line above ran successfully
```

See [docs/12_backup_restore.md](12_backup_restore.md) for the full backup
and restore playbook.
