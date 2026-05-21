# Authoring guide — writing email templates and landing pages

This guide is for the Operator (or anyone helping the Operator) who wants
to **write a new lure** from scratch. It assumes you've read the operator
guide ([docs/10_operator_guide.md](10_operator_guide.md)) and know how to
sign in to CyberSense.

The fastest way to learn is to read the two starter samples already in the
system:

- Email template: **`99 SAMPLE — Starter template`** (Admin → Templates → preview)
- Landing page: **`99 SAMPLE — Starter landing`** (Admin → Landing pages → preview)

Both are heavily commented. Copy them, change what you need, save as a new
template.

---

## 1. Mental model — what each piece does

```
┌───────────────────────────────────────────────────┐
│ EMAIL TEMPLATE                                     │
│   • Subject line                                   │
│   • HTML body                                      │
│   • One {{ URL }} click button                     │
│   • Per-recipient variables filled at send time    │
└────────────────────┬──────────────────────────────┘
                     │ recipient clicks
                     ▼
┌───────────────────────────────────────────────────┐
│ LANDING PAGE                                       │
│   • Mode A: lure (optional fake login form)        │
│   • Mode B: teaching moment (always)               │
│   • Switched by {% if Submitted %}                 │
└───────────────────────────────────────────────────┘
```

A campaign pairs ONE template with ONE landing page. Same landing can be
re-used across many templates if the teaching point is the same.

---

## 2. Available variables

### 2.1 In an email template

| Variable | Replaced with | Example |
|---|---|---|
| `{{ FirstName }}` | Recipient's first name (from Group → Targets) | `Mwila` |
| `{{ LastName }}` | Recipient's last name | `Phiri` |
| `{{ Email }}` | Recipient's email address | `mwila.phiri@example.com` |
| `{{ Department }}` | Department (HR directory) | `Finance` |
| `{{ Position }}` | Job title | `Senior Accountant` |
| `{{ URL }}` | **Per-recipient click URL** — `https://your-tunnel.com/c/<rid>` | unique per recipient |
| `{{ TrackingURL }}` | Tracking pixel URL — auto-injected, you don't need this | unique per recipient |
| `{{ Domain }}` | The look-alike domain in CYBERSENSE_DOMAIN env | `your-org-portal.example.com` |

Use `{{ FirstName or "Colleague" }}` as a defensive default so recipients
without a first name in HR data still get a polite greeting.

### 2.2 In a landing page

| Variable | Replaced with |
|---|---|
| `{{ FirstName }}`, `{{ LastName }}`, `{{ Email }}` | Same as the email |
| `{{ CampaignName }}` | The campaign that brought them here (shown in the teaching footer) |
| `{{ RID }}` | The recipient's unique campaign ID (16-char) |
| `{{ ReportMailbox }}` | The org phish-report mailbox, e.g. `phishreport@example.com` |
| `Submitted` | Boolean — `True` after the form is POSTed, `False` (or undefined) on first GET |

Switch between lure and teaching with `{% if Submitted %} … {% else %} … {% endif %}`.

---

## 3. Writing a new email template — the 7-minute walkthrough

### Step 1 — Decide what you're testing
Be specific:

- *"Will Finance click a vendor invoice link that mentions a bank-detail change?"*
- *"Will all staff click a 'shared document' link from someone named like the MD?"*

Vague tests like "will they click any phish?" produce vague data.

### Step 2 — Pick the persona
Who is the email pretending to be from? Match this to the lure type:

| Lure type | Realistic persona |
|---|---|
| IT urgency | Someone in your real ICT team — name varies per campaign |
| HR / payroll | "Human Resources", no individual name |
| Treaty / broker | A plausible-sounding broker (use a fictitious firm; don't impersonate a real broker) |
| Vendor invoice | A plausible-sounding vendor name |
| Executive request | Display-name forgery on a look-alike domain (see [docs/05_smtp_setup.md §7](05_smtp_setup.md)) |

### Step 3 — Open the Templates page and click "New template"
Admin → Templates → New template.

### Step 4 — Fill the basics
- **Name**: number it for ordering, then describe — `09 Finance Treasury Confirmation`
- **Description** (internal only): difficulty + audience + what it tests
- **Subject**: short, matches the persona, may use `{{ FirstName }}`

### Step 5 — Paste the starter HTML
Open the `99 SAMPLE — Starter template`, copy the HTML, paste it into your
new template's body, then change what you need:

- Update the header band — match it to your persona's department
- Update the body text — your lure copy
- Update the button label — what the button claims to do
- Update the signature — who the email is from
- Update the footer — keep it plausible

### Step 6 — Critical bits NOT to remove
- The `{{ URL }}` in the button's `href` — this is your only way to track clicks
- The `lang`, `meta charset`, and basic HTML structure — Outlook complains otherwise
- Per-recipient variables somewhere visible — `Dear {{ FirstName }}` is the bare minimum

### Step 7 — Save, then preview
Click **Save**, then click **Preview in new tab**. You'll see the email rendered with sample data (Mwila Phiri, Finance, Senior Accountant). If anything looks broken — unreplaced `{{ … }}` placeholders, layout warped, link wrong — fix and re-save.

---

## 4. Writing a new landing page — the same flow

### Step 1 — Decide what kind of landing this is

| If the campaign asks staff to | Use this landing pattern |
|---|---|
| ...click a link only (no login form) | Click-only — `capture_submit=False` — straight to teaching moment |
| ...type credentials into a fake login | Credential — `capture_submit=True` — Mode A lure → Mode B teaching |
| ...download or open an attachment | Click-only — landing acts as the "loading…" page that pivots to teaching |
| ...approve a fake action (MFA, OAuth consent) | Custom — usually click-only |

### Step 2 — Open Landing pages → New landing page
Admin → Landing pages → New landing page.

### Step 3 — Tick `capture_submit` appropriately
- **On** if your page contains a `<form method="post">` — a submit will count as a `submitted` event.
- **Off** if click-only — the click counts and that's the failure metric.

### Step 4 — Paste the starter HTML
Open `99 SAMPLE — Starter landing`. Copy. Paste into your new landing's body.

### Step 5 — Decide what to keep
- The `{% if Submitted %} … {% else %} … {% endif %}` structure
- The "nothing you typed was saved" reassurance
- The 2–3 red flags annotated for THIS lure (different per template — generic ones are weaker)
- The `{{ ReportMailbox }}` reference

### Step 6 — What NOT to put on a landing page
- Any code that tries to read form values server-side. The framework discards them; don't try to work around it.
- External tracking scripts (Google Analytics, Cloudflare Web Analytics, etc.) — pollutes data and breaches Data Protection Act expectations.
- A redirect to an external site — keep the lesson in-house.
- Anything resembling a real third-party brand (Absa, FNB, ZRA, ZICTA, etc.) — see boundary 1 in [docs/05_smtp_setup.md §1](05_smtp_setup.md).

### Step 7 — Save, then preview BOTH states
On the landing-page list, every landing has two preview links:

- **preview (pre-submit)** — what staff first see when they click
- **preview (teaching moment)** — what they see after submit (or, for click-only landings, immediately)

Open both. If either looks wrong, fix.

---

## 5. The five "bad practice" patterns to avoid

| Anti-pattern | Why it's bad |
|---|---|
| **All-caps subject lines** | Reads as spam to gateways and to alert staff. Defeats the test. |
| **No personalisation** | `Dear Sir/Madam` is easy to spot. Always use `{{ FirstName or "Colleague" }}`. |
| **One generic template for everyone** | Accountants don't get the same lures as underwriters. Specificity raises click rate AND training value. |
| **No red-flag annotation on the landing** | The click is the failure; the teaching moment is the *value*. If the landing just says "you failed", you've taught nothing. |
| **Reusing the same lure within 3 months** | Staff pattern-match. Rotate themes; track which staffer has seen which theme. |

---

## 6. Subject-line patterns that work

In a small workspace, these patterns tend to produce realistic click rates
without tripping gateway filters:

| Pattern | Example |
|---|---|
| Action verb + deadline | `Action required: confirm details by EOD` |
| Re: prefix | `Re: invoice escalation — Lusaka Office Supplies` |
| Recipient's name | `Salary review notice — {{ FirstName }}` |
| Internal acronym | `URGENT — Q1 treaty slip update` |
| Tone of routine | `Updated cession statement — please review` |

Patterns to **avoid**:

- `!!!!!`, `URGENT!!`, `IMPORTANT - READ NOW` — gateway-flagged
- `FW:` repeated multiple times — flagged
- Emoji in subject — many staff treat as spam
- Subject > 60 characters — truncates in Outlook preview

---

## 7. Difficulty calibration

When designing a yearly programme, aim for a mix:

| Difficulty | Click rate target (untrained) | Examples in library |
|---|---|---|
| **Easy** | 30–50% | `01 Password Expiry`, `02 HR Salary Notice` |
| **Medium** | 15–30% | `03 Updated Treaty Slip`, `04 Accountant Vendor Invoice`, `05 Underwriter Cession Statement` |
| **Hard** | 5–15% | `06 Manager Board Pack`, `07 MD Salary Review`, `08 MD Salary Review follow-up` |

After the first three campaigns you'll have real baseline numbers. Re-calibrate.

---

## 8. The complete checklist before saving a new template/landing

```
[ ] Name is numbered for ordering + describes the campaign
[ ] Description names difficulty + target group + what it tests
[ ] Subject line mentions {{ FirstName }} where appropriate
[ ] Body has at least one {{ URL }} link
[ ] Body uses at least 2 of {FirstName, LastName, Email, Department, Position}
[ ] No tracking pixel manually inserted (CyberSense adds it)
[ ] No third-party brand impersonation
[ ] Landing page has clear "this was a simulation" banner
[ ] Landing page lists 2–3 SPECIFIC red flags for this lure (not generic)
[ ] Landing page tells the user what to do next time
[ ] Landing page mentions {{ ReportMailbox }}
[ ] Previewed in BOTH states (pre-submit and post-submit) before saving
[ ] If using MD-impersonation: MD has per-campaign written consent
```

---

## 9. Worked example — going from idea to live template in 10 minutes

**Idea:** "Our claims team should be tested on a fake notification about a
new motor-vehicle claim awaiting their assessment."

### Outline
- **Audience:** Claims team only
- **Difficulty:** Medium — domain-specific language, plausible workflow
- **Pretext:** A notification from an internal claims-management system that a new claim is awaiting review
- **Lesson:** Even system-generated notifications can be spoofed; always confirm by opening the claims system directly

### Email template (paste into Admin → Templates → New)

```html
<!-- 10 Claims new-loss notification (Medium, click-only) -->
<!doctype html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;font-family:Calibri,Segoe UI,Arial,sans-serif;color:#222;">
  <div style="max-width:600px;margin:0 auto;padding:22px;">
    <p>Hi {{ FirstName or "team" }},</p>

    <p>A new motor-vehicle loss has been logged against treaty
      <strong>MV-2026-0847</strong> and assigned to your queue. Please
      acknowledge receipt and review by EOD so we can confirm with the cedant.</p>

    <p style="margin:22px 0;">
      <a href="{{ URL }}"
         style="background:#1d4e89;color:#fff;text-decoration:none;
                padding:10px 18px;border-radius:3px;font-weight:600;">
        Open claim MV-2026-0847
      </a>
    </p>

    <p>The treaty slip and supporting docs are attached on the portal.</p>

    <p>Thanks,<br>Claims Management System<br>(auto-generated — do not reply)</p>
  </div>
</body>
</html>
```

Subject: `New loss notification — MV-2026-0847 awaiting your review`
Description: `Medium · system-notification lure · Claims only`

### Landing page (paste into Admin → Landing pages → New)

Click-only — `capture_submit` unticked. Copy the `99 SAMPLE — Starter landing`,
delete the entire `{% else %}` block (no form needed), and rewrite the
"What this exercise was testing" section to mention:

- Red flag 1 — *the URL bar.* Real claims-system notifications open inside the claims system, never from an email link.
- Red flag 2 — *the "do not reply" line.* Real internal systems give you a person to escalate to.
- Red flag 3 — *the treaty number is unfamiliar.* Cross-check against your queue before clicking.

### Wire them into a campaign

Admin → New campaign:
- Name: `2026-07 Claims — Loss notification phish`
- Template: `10 Claims new-loss notification`
- Landing: `Claims — Learning` (the one you just created)
- Group: `Claims team`
- Sender: your tested M365 / SES profile
- Send window: 60 min

Launch. Monitor. Report. Coach as needed.

That's the full loop, end to end.

---

## 10. Where to read more

- [docs/05_smtp_setup.md](05_smtp_setup.md) — how the From-address relates to the lure (display-name forgery on look-alike domains)
- [docs/06_per_role_campaigns.md](06_per_role_campaigns.md) — the role-targeting and stagger-window playbook
- [docs/10_operator_guide.md](10_operator_guide.md) — the broader operations manual
- The HTML of the `99 SAMPLE` template/landing — the canonical reference you can always read again
