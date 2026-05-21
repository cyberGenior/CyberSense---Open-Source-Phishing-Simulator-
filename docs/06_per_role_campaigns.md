# Running per-role campaigns (small workspace, mixed roles)

For a 13-person workspace where staff sit together and would otherwise compare
notes, the recipe is:

1. **Different lures per role** — accountants get an accountant-shaped email, underwriters get a treaty-shaped email, etc.
2. **Staggered send times** — each recipient's email lands at a different minute.
3. **One universal campaign per quarter** — the salary-from-the-MD lure that applies to everyone.

This document is the operator's playbook for the first such cycle.

---

## 1. Build role-based groups first

Admin → **Groups & targets** → **New group**, one per role. Suggested groups for {your organisation}:

| Group | Targets | Lure template to use |
|---|---|---|
| **Accountants** | Finance staff handling invoices, payments, reconciliations | `04 Accountant Vendor Invoice` |
| **Underwriters / Claims** | UW, Claims, Actuarial | `05 Underwriter Cession Statement` |
| **Heads & Management** | Heads of Department + Exec Assistants | `06 Manager Board Pack` |
| **All staff** | Everyone (used for the MD salary lure once per quarter) | `07 MD Salary Review (universal)` |

Bulk-add format in the targets textarea — one per line:

```
email,First,Last,Department,Position
mwila.phiri@example.com,Mwila,Phiri,Finance,Accountant
sarah.banda@example.com,Sarah,Banda,Finance,Senior Accountant
```

If you maintain the master list in HR's Excel export, paste columns directly.
A target can be in more than one group (e.g. a Head of Finance is in **All staff**
*and* **Heads & Management**) — they'll get two different campaigns in different weeks.

---

## 2. Stagger sends so colleagues don't compare in real time

When creating a campaign:

| Field | What to put |
|---|---|
| **Launch at** | Leave blank for "as soon as I click Launch", or pick a specific UTC time (e.g. `2026-05-21T07:00`). |
| **Send window (minutes)** | **60 to 120 minutes** for a workspace of ~13 people. |

How it works under the hood:

- On launch, CyberSense generates one `Result` row per non-excluded target with status = `pending` and a randomised `scheduled_at` within the window.
- A background worker (`send_due_results`) wakes up every 20 seconds and sends any Result whose `scheduled_at` is in the past.
- Each recipient sees the email land at their own time. From the recipient's perspective there is no pattern.

For a 13-person workspace with a 60-minute window, the expected gap between successive sends is ~4.6 minutes. That is enough that someone receiving the email at 09:14 will not see a colleague receiving the same email at 09:18.

---

## 3. The recommended yearly cadence

Mix difficulty and audience. Don't send only credential-phish or staff will pattern-match.

| Month | Audience | Template | Window |
|---|---|---|---|
| 1 | All staff (baseline) | `01 Password Expiry` | 90 min |
| 2 | Accountants only | `04 Accountant Vendor Invoice` | 60 min |
| 3 | Underwriters / Claims only | `05 Underwriter Cession Statement` | 60 min |
| 4 | All staff (universal, MD lure) | `07 MD Salary Review (universal)` | 120 min |
| 5 | Heads & Management only | `06 Manager Board Pack` | 60 min |
| 6 | All staff (mixed) | `02 HR Salary Notice` | 90 min |
| 7 | Accountants only (new template) | author from `04` | 60 min |
| 8 | All staff | `03 Updated Treaty Slip` | 90 min |
| 9 | Heads & Management | author from `06` | 60 min |
| 10 | All staff | new theme | 90 min |
| 11 | Underwriters / Claims | new theme | 60 min |
| 12 | All staff (year-end retro mix) | mix | 120 min |

Per-role campaigns should fire on the **first business day of the month** so the data normalises across reporting periods.

---

## 4. The MD-impersonation campaign — special handling

The `07 MD Salary Review` template impersonates the MD by **display name** (in the From header) on a domain {your organisation} owns. Outlook renders the display name prominently and most staff will not notice that the underlying domain is `your-org-portal.example.com` rather than `example.com`. That mismatch IS the lesson.

### Non-negotiable before sending this template

1. **Per-campaign written consent from the MD.** Not blanket — a one-line approval for this specific run:
   > *"I authorize CyberSense to use my name in the awareness exercise scheduled for [date]. Signed, C. Mwale, MD."*

2. **Sending Profile From-address must include the display name in RFC 5322 format:**
   ```
   "Christopher Mwale (Managing Director)" <office@your-org-portal.example.com>
   ```
   Paste exactly that — quotes around the name, then a space, then the angle-bracketed address.

3. **Defender for Office 365 allowlist.** Add `your-org-portal.example.com` to the Anti-Phishing policy's "Trusted senders and domains" so simulations pass but real impersonation attempts still quarantine. Without this, Defender will catch your own simulation as an impersonation event and skew the data.

4. **Pre-launch SOC notice.** Before sending an MD-impersonation lure, post in the SOC channel: *"Simulation T-60min — MD-impersonation lure, sending from office@your-org-portal.example.com. Ignore any impersonation alerts citing this address until campaign closes."*

5. **Tighten the window.** For this specific campaign, use a longer window (120 min) so the natural emotional reaction is spread out — staff calling/messaging each other to "did you see this from the MD?" should be diluted enough to be useful behavioural data.

### What this lure measures

- **Click rate** — emotional susceptibility on a salary lure.
- **Critical:** **how many staff verify by walking to HR, calling the MD's PA, or replying directly?** This is harder to measure but is the *good* behaviour. Track it via the report-mailbox forward rate + comments.
- **Time-to-first-report** — does anyone forward the suspicious "MD" email to `phishreport@example.com` within minutes? That's your culture metric.

### What this lure does NOT do

- It does **not** use the MD's real `example.com` mailbox.
- It does **not** store any password staff might type into the landing form.
- It does **not** result in HR or disciplinary action for staff who click — coaching only, supportive tone.

---

## 5. Recommended landing-page reuse

You don't need a new landing page for every template — the existing three cover most cases:

| If your template is... | Use this landing page |
|---|---|
| Credential phish (login form) | `01 Credential — Learning` |
| Attachment-style lure | `02 Attachment — Learning` |
| Treaty / domain-specific | `03 Treaty — Learning` |
| MD salary review (universal) | author a new "04 MD Salary — Learning" for the role-specific debrief |

For the MD salary campaign specifically, write a learning page that explicitly:

- Tells the user the message was a simulation, no real salary change.
- Explains that **even an email from the MD must be verified through a second channel** before acting on it (this is the BEC defence training point).
- Reassures: no credentials were captured, no individual will be disciplined for clicking.

---

## 6. Quick reference — creating one per-role campaign

```
1. Admin → New campaign
2. Name:           "2026-06 Accountants — Invoice escalation"      ← include date
3. Email template: 04 Accountant Vendor Invoice
4. Landing page:   01 Credential — Learning  (or attachment, per lure)
5. Group:          Accountants
6. Sender:         M365  (or your chosen profile)
7. Launch at:      2026-06-03T07:00  (UTC; first business day of month)
8. Send window:    60
9. Create → review on detail page → Launch.
```

The campaign detail page will show you the per-recipient scheduled times, the
pending count draining as the background worker fires, and the four-state
telemetry as recipients open / click / submit / report.
