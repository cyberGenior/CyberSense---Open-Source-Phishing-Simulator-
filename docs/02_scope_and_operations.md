# ANNEX A — CyberSense Scope and Operations Document

**Version:** 0.1 (draft, pre-authorization)
**Owner:** Head of ICT, {Your Organisation}
**Last updated:** 2026-05-20

---

## 1. Purpose

To define, in operational terms, how the CyberSense phishing-simulation programme is run, by whom, against whom, and under what guard-rails — so that an auditor, regulator, or new staff member can understand the programme from this single document.

## 2. Roles and Responsibilities

| Role | Holder | Responsibilities |
|---|---|---|
| Programme Sponsor | MD / CEO | Annual approval; receives quarterly summary |
| Programme Owner | Head of ICT | Approves each campaign; signs the per-campaign launch sheet |
| Programme Operator | ICT Assistant | Designs templates, configures campaigns, runs sends, produces reports |
| Programme Reviewer | Internal Audit | Annual review; right of access to all logs |
| Data Protection liaison | DPO (or Head of ICT, acting) | Reviews DPIA annually; handles any subject-access requests |
| Pastoral liaison | Head of HR | Reviews coaching pathway; maintains opt-out list |

## 3. Per-campaign workflow

```
1. Concept           — Operator drafts template + landing page from the approved library
2. Pre-launch sheet  — One A4 page: theme, target group, send window, expected click rate
3. Approval          — Head of ICT signs the pre-launch sheet (e-signature acceptable)
4. SOC notice        — Operator notifies SOC mailbox 24h before launch (private channel)
5. Opt-out scrub     — HR returns the current opt-out list; targets are removed
6. Launch            — Send window is spread over 2–4 hours, not a single burst
7. Live monitoring   — Operator watches the kill-switch dashboard; abort if real incident
8. Close             — 72 hours after launch, campaign is closed; results are frozen
9. Debrief email     — All targets (clicked or not) receive a learning summary
10. Coaching         — Repeat clickers (3+ in 12 months) get 1:1 from Head of ICT
11. Reporting        — Aggregate stats added to monthly KPI dashboard
```

## 4. Approved campaign themes — Year 1 plan

| Month | Theme | Difficulty | Lure type | Target group |
|---|---|---|---|---|
| 1 | IT Password Expiry | Easy | Credential phish | All staff (baseline) |
| 2 | HR Salary Notice | Easy | Attachment phish | All staff |
| 3 | Updated Treaty Slip | Medium | Link phish | Underwriting + Claims |
| 4 | MD's Quick Favour (BEC) | Hard | Reply-bait | Finance + Exec Assistant |
| 5 | M365 OAuth Consent | Hard | Consent phish | All staff |
| 6 | Scan QR — Staff Directory | Medium | Quishing | All staff |
| 7 | Broker Bank Detail Change | Hard | BEC variant | Finance + Operations |
| 8 | Power Outage Update | Easy | Link phish | All staff |
| 9 | Holiday Greeting eCard | Easy | Attachment phish | All staff |
| 10 | DocuSign Treaty Signature | Medium | Credential phish | Underwriting + Legal |
| 11 | Outlook Storage Quota | Easy | Credential phish | All staff |
| 12 | Year-end retrospective campaign (all themes mixed) | Mixed | Mixed | All staff |

Any new theme requires Head of ICT sign-off; this list is the standing authorization.

## 5. Data captured per recipient

| Field | Source | Retention |
|---|---|---|
| Recipient ID (RID) — random 16-byte hex | Generated at campaign create | 12 months |
| First name, last name, e-mail, department | HR directory snapshot | 12 months |
| Sent timestamp | SMTP send log | 12 months |
| Opened timestamp | Pixel hit | 12 months |
| Clicked timestamp + user-agent + source IP | Click handler | 12 months |
| Submitted-credentials flag (boolean only) | Landing-page POST handler | 12 months |
| Reported timestamp | IMAP poll of `phishreport@example.com` | 12 months |

Aggregate (department, month, theme) data retained for 5 years.

## 6. Data NOT captured

- The contents of any password, OTP, or other authentication factor entered on a simulated login page.
- Browser history, cookies, or any data from the recipient's machine beyond a single user-agent string.
- Personal information beyond what is already in the HR directory.

## 7. Infrastructure

- Single Ubuntu 22.04 LTS VM inside the {your organisation} network, accessible from internet only on port 443 of the look-alike domain.
- Backup snapshots weekly; logs rotated to encrypted internal storage; both purged on the 12-month retention boundary.
- Administrative access (SSH + admin web UI) restricted to the ICT Subnet via firewall ACL.
- All admin actions logged to an append-only audit log accessible to Internal Audit on request.

## 8. Kill-switch

A single command on the CyberSense server (`cybersense killswitch`) does the following in one action:

1. Stops the campaign scheduler.
2. Returns 410 Gone on all phishing-site URLs and landing pages.
3. Disables outbound SMTP.
4. Posts a notice to the ICT and SOC channels.

The Operator may trigger it at any time. Head of ICT may direct its use. The command is documented in `docs/runbook.md`.

## 9. Quarterly metrics reported to Executive Management

- Click rate (org-wide and per department), trend
- Credential-submit rate, trend
- Report rate (forwards to `phishreport@`), trend
- Repeat-clicker population size (no names), trend
- Median time-to-first-report — proxy for SOC readiness

No individual is named. No "league table" by department is published externally.

## 10. Review

This document is reviewed annually by the Head of ICT and Internal Audit, and re-approved by the Programme Sponsor.
