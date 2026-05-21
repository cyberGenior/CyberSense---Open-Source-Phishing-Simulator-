# Data Protection Impact Assessment (DPIA) — CyberSense

**Programme:** CyberSense — internal phishing-simulation and cyber-awareness platform
**Data controller:** {Your Organisation}
**Data controller representative:** Head of ICT
**DPO / DPO acting:** ___________________
**Document version:** 0.1 (draft for DPO/HR/Legal review)
**Date:** _____ / _____ / 2026
**Classification:** INTERNAL — RESTRICTED

---

## How to use this document

Sections 1–5 are scaffolded from the programme's existing governance
documents and the application's architecture. They describe what the
programme actually does. The Operator (ICT Assistant) prepared them.

Sections 6–10 require **active input from the Data Protection Officer**
(or, in the DPO's absence, the Head of HR jointly with Legal Counsel).
They contain risk decisions and lawful-basis determinations that the
Operator alone cannot make.

Once sections 6–10 are completed, the document is signed (section 11) and
becomes the legally-binding DPIA for the programme. It is reviewed and
re-signed annually, or sooner if any of sections 1–5 materially change.

Gaps awaiting input are marked with `[DPO TO COMPLETE]`.

---

## 1. Programme overview

CyberSense conducts **simulated phishing exercises** against {your organisation} staff
to measure susceptibility to social-engineering attacks and to deliver
targeted just-in-time training. The programme operates under written
authorisation (`docs/01_authorization_memo.md`) and within the operational
boundaries set out in `docs/02_scope_and_operations.md`. Staff are notified
of the programme's existence — but not of individual campaign timing — via
the staff handbook paragraph (`docs/04_staff_notice.md`).

The programme is technical (an application) and behavioural (a workflow
including pre-launch checks, opt-out scrub, coaching pathway). This DPIA
covers both dimensions.

---

## 2. Description of the processing

### 2.1 What happens, step-by-step

1. **Recipient list ingestion** — the Operator imports a list of work email
   addresses + names + departments from the HR directory into a Group within
   CyberSense.
2. **Opt-out scrub** — before each campaign, HR confirms which staff are on
   bereavement / medical / maternity leave or under disciplinary process,
   and the Operator marks those targets as `excluded` (skipped at send).
3. **Campaign launch** — the application sends a simulated phishing email to
   each in-scope recipient via the configured SMTP relay. Each email is
   tagged with the header `X-CyberSense-Simulation: true`.
4. **Tracking** — when a recipient opens the email, clicks the lure link, or
   submits a form on the landing page, the application records the event
   timestamp, source IP, and user-agent string against that recipient's
   Result row.
5. **Learning landing page** — every recipient who clicks the lure is shown
   a teaching page explaining the red flags they missed.
6. **Aggregate reporting** — at campaign close, an aggregate report
   (department-level rates, no individual names) is produced for management
   and the Risk Committee.
7. **Per-individual data** — retained for ICT coaching purposes. Visible to
   the Operator and the Head of ICT only. Shared with a named individual's
   line manager only after three failed simulations within a rolling
   12-month window.
8. **Retention** — per-individual data is purged after 12 months. Aggregate
   trend data is retained for 5 years.

### 2.2 What does NOT happen

The application is architected such that **the values typed into simulated
login forms are never read, written or logged**. This is enforced in code
(`cybersense/blueprints/phish.py:submit()`) and verified by the smoke test
(`tests/test_smoke.py`) which asserts that a canary password submitted via
the form does not appear in any column of any row in the database.

No biometric data, no health data, no financial-account data, no political
opinion, no religious belief, no special-category personal data per
sections 4–5 of the Data Protection Act 2021 is processed.

---

## 3. Purpose

To **measure, reduce, and demonstrably manage** the residual risk that
{your organisation} staff will be successfully phished by a real attacker. Concrete
purposes:

1. Measure baseline susceptibility per department and over time.
2. Deliver in-context training (the post-click learning page).
3. Identify individuals needing 1:1 coaching after repeated failures.
4. Evidence to the Pensions and Insurance Authority (PIA), Internal Audit,
   and external auditors that the Company actively manages human-factor
   cyber risk.
5. Reduce the probability and impact of a real business-email-compromise
   (BEC) or ransomware-via-phishing event.

The processing is **not** for: marketing, performance review,
identification of staff for disciplinary action, or any purpose outside
information-security improvement.

---

## 4. Categories of personal data processed

| Category | Source | Fields | Stored? |
|---|---|---|---|
| **Identification** | HR directory | First name, last name, work email | Yes — `Target` table |
| **Employment context** | HR directory | Department, position | Yes — `Target` table |
| **Behavioural — campaign events** | Application generated | Sent / opened / clicked / submitted / reported timestamps, per recipient per campaign | Yes — `Result` and `Event` tables |
| **Technical** | Recipient's browser at click time | Source IP, user-agent string | Yes — last value only on `Result`; full history on `Event` |
| **Operator activity** | Application audit log | Operator username, action, timestamp, detail | Yes — `AuditLog` table |
| **Authentication** | Operator at login | Username, password hash, last login timestamp | Yes — `User` table (passwords hashed with scrypt, never plaintext) |

Personal data **explicitly NOT** processed:
- Password values (any form: text, hashed, encrypted)
- Date of birth, gender, national ID
- Bank or salary details (although a campaign template may *mention* a fake
  salary letter, no real salary data ever enters the system)
- Health, religion, ethnicity, political views, sexual orientation
- Geolocation beyond city-level inferred from IP
- Browsing history, cookies, or any client-side data beyond the user-agent

---

## 5. Data subjects

| Data subject | In-scope? | Lawful basis (proposed) |
|---|---|---|
| {your organisation} permanent employees | Yes | Legitimate interest — security of employer's information assets and of cedant/insured personal data they handle |
| {your organisation} contractors with `@example.com` mailbox | Yes | Same; covered by contractor agreement |
| Board members | **No** | Excluded — sensitivity of communications with board outweighs training value |
| External brokers, cedants, vendors | **No** | Cannot lawfully process for this purpose; out of scope |
| Customers / insureds | **No** | Out of scope |
| The Operator and other ICT users | Yes | Necessary processing — they must authenticate to operate the programme |

Approximate population: __ permanent staff + __ contractors. `[DPO TO CONFIRM
HEADCOUNT — gives the volumetric basis for the LIA balance test in §7.]`

---

## 6. Lawful basis and Legitimate Interests Assessment (LIA)

`[DPO TO COMPLETE — this section sets the entire legal posture of the programme.]`

### 6.1 Proposed lawful basis (Data Protection Act 2021, s.11)

**Legitimate interest** of the controller ({Your Organisation}) in
safeguarding its information systems, the personal data of its cedants
and insureds entrusted to it, and the continuity of its reinsurance
operations.

### 6.2 LIA — three-part test

**A. Purpose test — is the interest legitimate?**
`[DPO TO COMPLETE]` — proposed answer: Yes. Cyber risk is a recognised top-three
risk for financial institutions; the programme directly mitigates the leading
breach vector (phishing); PIA ICT guidance explicitly identifies
human-factor controls as expected; failure to operate such a programme would
itself be a finding in any modern ICT audit.

**B. Necessity test — is the processing necessary to achieve the interest?**
`[DPO TO COMPLETE]` — proposed answer: Yes. Technical controls (gateway
filtering, MFA, EDR) reduce but do not eliminate phishing risk. Awareness
training reduces residual risk; simulation is the only objective way to
measure whether awareness training works. Less-intrusive alternatives
(classroom-only training, periodic surveys) do not measure susceptibility
under realistic conditions and would not satisfy a reasonable audit
standard.

**C. Balancing test — are the interests overridden by data subject rights?**
`[DPO TO COMPLETE]` — proposed answer: No, on the following conditions, ALL of which the
programme already meets:

| Condition | How CyberSense meets it |
|---|---|
| Staff are informed in general that simulations occur | Staff handbook paragraph (`docs/04_staff_notice.md`) |
| No credential values are stored | Architectural safety rail; smoke-test verified |
| No public shaming | Aggregate reports only by department; individual data role-gated |
| No disciplinary action from a single failure | Documented in `docs/02_scope_and_operations.md §10` |
| Opt-out path for vulnerable staff | HR opt-out list applied at every launch (Target.excluded flag) |
| Per-individual data retained only as long as needed | 12-month retention boundary |
| Robust security on the data we do hold | See section 9 |
| Easy mechanism for data subject access requests | See section 10 |

### 6.3 DPO's reasoned conclusion

`[DPO TO COMPLETE — single paragraph stating whether legitimate interest is
established on the conditions above, or whether additional safeguards are
required, or whether processing should not proceed at all.]`

---

## 7. Recipients and disclosures

### 7.1 Internal recipients

| Who | Receives | When |
|---|---|---|
| Programme Operator (ICT Assistant) | All data | Continuously |
| Head of ICT | All data | On request; sees the People view |
| Line manager of a "high-risk" individual | Name + click history of that one individual | After 3 fails in 12 months |
| Head of HR | Aggregate department-level rates | Quarterly |
| MD / Executive Management | Aggregate org-level rates | Quarterly |
| Risk Committee / Board | Aggregate org-level trend | Annually |
| Internal Audit | All data + audit log on request | During scheduled audit |

### 7.2 External recipients

| Who | Receives | When |
|---|---|---|
| External auditor | Aggregate department-level rates + audit log evidence of programme operation | Annual audit cycle, under NDA |
| Pensions and Insurance Authority (PIA) | High-level summary in annual ICT Risk Return | Annual |
| Microsoft (M365 SMTP relay vendor) | Sender/recipient envelope of simulated emails as part of normal mail transit | At send time |
| Cloudflare (tunnel provider) | TLS-terminated request metadata + body for tracking endpoint hits | At click time |
| AWS (if SES is the chosen relay) | Same as M365 above | At send time |

`[DPO TO COMPLETE]` — adequacy / safeguards for cross-border transfers:

| Vendor | Likely data residency | Adequacy / safeguard |
|---|---|---|
| Microsoft 365 | EU/UK + USA | Microsoft publishes a DPA + SCCs; tenant settings can constrain to EU region |
| Cloudflare | Global CDN | Cloudflare publishes a DPA + SCCs; available in their dashboard |
| AWS SES | Region-pinned (operator chooses) | Pin to `eu-west-1` or closest adequate region |

The Operator is to obtain and attach the executed DPAs/SCCs to this DPIA
as an appendix at the time of DPO sign-off.

---

## 8. Retention

| Data | Retention |
|---|---|
| Per-individual `Target`, `Result`, `Event` records | **12 months from creation** |
| Per-campaign aggregate `Result` data (counts only, no per-individual rows) | 5 years |
| `AuditLog` | 7 years (financial-records standard) |
| `User` accounts (deactivated, not deleted) | While the audit log references them |
| `.eml` files in `instance/caught_mail` (dev/test only — never production) | 7 days |

Purge mechanism: annual scheduled job (not yet automated; manual cron in v1
— `flask shell` script). `[DPO TO CONFIRM that manual purge is acceptable for
v1, or require automated.]`

---

## 9. Technical and organisational safeguards

### 9.1 Technical

| Safeguard | Implementation |
|---|---|
| Application access control | Flask-Login, scrypt password hashing, forced first-login password change, account deactivation (no delete) |
| Database | SQLite under a Docker named volume; file permissions root-owned, app reads as UID 10001 |
| Encryption in transit | TLS via Cloudflare tunnel for all tracking endpoints; SMTP STARTTLS for outbound mail |
| Encryption at rest | `[DPO TO COMPLETE — currently not implemented; on Phase 3 roadmap. DPO to decide whether this is acceptable for v1 given the data sensitivity.]` |
| No credential capture | `submit()` discards form values; smoke test asserts canary password absent from every row |
| Kill switch | Single CLI command halts sends and returns HTTP 410 on every tracking endpoint |
| Audit log | Every operator action recorded with username, timestamp, action, detail |
| Backups | `[DPO TO COMPLETE — operator to specify backup mechanism, frequency, retention, encryption.]` |
| Container hardening | Non-root runtime UID 10001, no shell user, `tini` PID 1, minimal base image |

### 9.2 Organisational

| Safeguard | How it's enforced |
|---|---|
| Authorisation per campaign | Pre-launch checklist signed by Head of ICT each time |
| Opt-out list | HR confirms before every launch; Operator applies via `Target.excluded` flag |
| Aggregate-by-default reporting | Management never sees per-individual data; coaching-grade access role-gated |
| No-shame policy | Documented in `docs/02_scope_and_operations.md §10` |
| Coaching pathway | After 3 fails / 12 months, 1:1 with line manager + Head of ICT |
| Annual review | This DPIA re-signed annually; authorisation memo re-signed annually |
| Operator training | The Operator reads `docs/10_operator_guide.md` before first campaign |
| Internal Audit access | Audit log + raw DB on request |

---

## 10. Data subject rights

`[DPO TO COMPLETE — this section confirms the mechanism by which staff can
exercise their DPA 2021 rights. The Operator is to support whatever
mechanism the DPO sets out; the application architecture allows for all of
the below.]`

| Right (DPA 2021) | Application support |
|---|---|
| Right of access (s.32) | Operator can produce a per-individual extract from the People view + Audit log query. SLA: `[DPO TO SET — DPA 2021 default 30 days]` |
| Right to rectification (s.33) | Operator can edit `Target` rows via the admin UI |
| Right to erasure (s.34) | Operator can mark target Excluded (preserves history) or hard-delete (severs Results — historical aggregates preserved). DPO to decide default response |
| Right to restriction of processing (s.35) | Mark target Excluded — no further campaigns will send to that person |
| Right to data portability (s.36) | CSV export per campaign already exists; per-individual portable extract producible on request |
| Right to object (s.37) | Same as restriction — Exclude flag |
| Right to lodge a complaint with the DPC (s.55) | Staff handbook paragraph informs staff of this right `[DPO TO ADD the DPC contact details to docs/04_staff_notice.md]` |

---

## 11. Risk assessment

| # | Risk | Likelihood (L/M/H) | Severity (L/M/H) | Inherent risk | Mitigation | Residual risk |
|---|---|---|---|---|---|---|
| 1 | Staff member feels personally targeted / harassed | M | M | Medium | Aggregate reporting; no public shaming; 3-fail threshold; no disciplinary outcomes; opt-out path | Low |
| 2 | A real attacker observes the look-alike domain and weaponises it | L | H | Medium | {your organisation} owns the domain; SPF/DKIM/DMARC configured; domain renewed annually; SOC monitors | Low |
| 3 | Campaign mistaken for real attack — wastes SOC time | M | L | Low-Med | `X-CyberSense-Simulation` header on every send; SOC pre-notified before each launch | Low |
| 4 | Per-individual data leaked from CyberSense | L | H | Medium | Limited surface (one container, one DB file); Operator-only role for now; on Phase-3 roadmap: encrypt at rest | Medium `[DPO to decide acceptability]` |
| 5 | Operator credentials compromised | L | H | Medium | Forced first-login password change; password hashing; audit log shows every action; future: MFA on the admin UI | Low-Med |
| 6 | Cross-border transfer issues (M365/Cloudflare) | M | M | Medium | Vendor DPAs + SCCs; data minimised; tenant region settings | Low |
| 7 | Retention period exceeded | L | M | Low-Med | Annual purge ritual `[DPO to confirm acceptable; recommend automated]` | Low |
| 8 | DPC complaint by a staff member | L | M | Low-Med | Programme is transparent (handbook); minimised; lawful basis documented; opt-out honoured | Low |
| 9 | DPIA itself out of date when new feature lands | M | M | Medium | This DPIA is reviewed at every Tier-1+ feature addition (defined in `docs/09_polish_and_api_plan.md`) | Low |
| 10 | Operator hits "test" template send to a real external address by mistake | L | M | Low-Med | Send-test field requires an explicit address; SMTP profile authentication uses dedicated programme mailbox (visible separately to Internal Audit) | Low |

`[DPO TO COMPLETE — confirm risk ratings or revise. The matrix above is the
Operator's working assessment; the DPO's judgment is what governs.]`

---

## 12. Consultation

`[DPO TO COMPLETE — record dates and outcomes of consultation with:]`

- Head of ICT
- Head of HR
- Internal Audit
- Legal Counsel (if separate from DPO)
- Microsoft 365 tenant administrator (if SMTP AUTH / Send-As permissions involved)
- Staff representatives (if applicable under any union or staff-committee arrangement)

For each: name, date, summary of feedback, action taken.

---

## 13. Conclusion and decision

`[DPO TO COMPLETE — one paragraph reaching one of three conclusions:]`

- ☐ **Proceed** — risks are acceptable on the conditions documented; programme may launch.
- ☐ **Proceed with conditions** — list specific additional safeguards that must be in place first.
- ☐ **Do not proceed** — risks outweigh benefits in their current form; specify what would need to change for a future re-DPIA to reach a different decision.

---

## 14. Sign-off

By signing below, the undersigned confirm that this DPIA has been read,
understood, and (subject to the conclusion in section 13) is binding on
the operation of the CyberSense programme.

| Role | Name | Signature | Date |
|---|---|---|---|
| Data Protection Officer | _______________________ | _______________________ | ____ / ____ / 2026 |
| Head of ICT | _______________________ | _______________________ | ____ / ____ / 2026 |
| Head of Human Resources | _______________________ | _______________________ | ____ / ____ / 2026 |
| Head of Internal Audit (noted) | _______________________ | _______________________ | ____ / ____ / 2026 |
| Programme Operator | _______________________ | _______________________ | ____ / ____ / 2026 |

---

## 15. Review

| When | Trigger | Action |
|---|---|---|
| Every 12 months | Calendar | Re-sign this document with no changes if nothing has changed |
| Any Tier-1+ feature addition (per `docs/09_polish_and_api_plan.md`) | New functionality | Operator updates §§1–5; DPO re-reviews §§6–11 |
| Any data protection incident involving CyberSense | Trigger event | Full re-assessment within 30 days |
| Any change in Zambia Data Protection Act regulations or DPC guidance | External | Full re-assessment within 90 days |
| Operator handover | Personnel | Re-sign to confirm the new Operator has read and accepted |

---

## Appendix A — Documents that form part of this DPIA

- `docs/01_authorization_memo.md` — programme authorisation
- `docs/02_scope_and_operations.md` — operational guard-rails
- `docs/04_staff_notice.md` — staff disclosure paragraph
- `docs/05_smtp_setup.md` — relay vendor + look-alike domain ownership
- `docs/06_per_role_campaigns.md` — role-based targeting pattern
- `docs/10_operator_guide.md` — what the Operator does day to day
- `cybersense/blueprints/phish.py` — the credential-discard safety rail (source code)
- `tests/test_smoke.py` — automated verification that the safety rail holds

## Appendix B — Documents to be attached at DPO sign-off

- Executed Microsoft 365 Data Processing Addendum + SCCs (if M365 SMTP used)
- Executed Cloudflare Data Processing Addendum + SCCs
- Executed AWS Data Processing Addendum + SCCs (if SES is used)
- HR opt-out procedure document
- The most recent quarterly aggregate report (after the first campaign cycle)

## Appendix C — Open questions for the DPO

Captured during preparation; awaiting DPO determination:

1. Is the proposed lawful basis (legitimate interest) appropriate, or
   should consent be obtained instead? *(Consent is generally inappropriate
   for this purpose because it would make the simulation worthless — if
   staff consent to receive simulated phish, they pattern-match them.
   This is the standard industry position but the DPO should confirm.)*
2. Is automated annual purge required, or is the manual `flask shell`
   procedure acceptable for v1?
3. Is at-rest encryption of the SQLite DB required for v1, or acceptable
   on Phase-3 roadmap?
4. What is the SLA for responding to a Subject Access Request?
5. Should the staff handbook paragraph also include the DPC's contact
   details for complaint escalation?
6. Are board members truly out of scope, or should a separate awareness
   programme exist for them?
