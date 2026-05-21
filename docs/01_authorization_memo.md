# INTERNAL MEMO — AUTHORIZATION FOR PHISHING SIMULATION PROGRAMME

**To:** Managing Director / Chief Executive Officer
**Cc:** Head of Human Resources; Head of Internal Audit; Data Protection Officer
**From:** Head of Information & Communication Technology
**Prepared by:** ICT Assistant, ICT Department
**Date:** _____ / _____ / 2026
**Subject:** Request for authorization to operate an internal phishing-simulation and cyber-awareness programme ("CyberSense")
**Classification:** INTERNAL — RESTRICTED

---

## 1. Background

Phishing is the single most common initial-access vector for cyber-attacks on financial institutions globally, and the reinsurance sector — with its high-value wire transfers and document-heavy email workflow — is a particularly attractive target. Industry benchmarks (Verizon DBIR, IBM X-Force) consistently attribute over 80% of confirmed breaches to a human element, most often a phishing email.

Technical controls (email gateway filtering, multi-factor authentication, endpoint protection) materially reduce — but do not eliminate — this risk. The residual risk is closed only by a trained and alert workforce.

## 2. Proposal

The ICT Department proposes to design, build and operate an **internal phishing-simulation platform ("CyberSense")**, modelled on the open-source Gophish framework, for the exclusive purpose of:

- Measuring {Your Organisation}'s current susceptibility to common phishing techniques;
- Delivering targeted, just-in-time training to staff who click, submit credentials, or report;
- Reporting aggregate trends to Executive Management and the Risk Committee on a quarterly basis;
- Demonstrating to the Pensions and Insurance Authority (PIA), and external auditors, that the Company actively manages cyber human-risk.

## 3. Scope

| Item | Detail |
|---|---|
| In scope | All employees and contractors with a `@example.com` mailbox |
| Out of scope | Board members, external brokers, cedants, third-party vendors |
| Channels | E-mail only (no SMS, no telephone, no in-person social-engineering) |
| Cadence | One simulated campaign per calendar month, plus an annual baseline |
| Look-alike domain | A domain registered by {your organisation} itself (e.g. `your-org-portal.example.com`) — never the brand of a third party |
| Hosting | On an internal VM within the {your organisation} ICT environment; no third-party SaaS receives staff response data |

## 4. Data handling and legal basis

The programme complies with:

- **Cyber Security and Cyber Crimes Act No. 2 of 2021** — operates under express written authorization of the data controller, satisfying the "authorized access" standard.
- **Data Protection Act No. 3 of 2021** — lawful basis is **legitimate interest** in safeguarding the Company's information assets and the personal data of cedants and insureds. A Data Protection Impact Assessment (DPIA) is attached as Annex B.
- **PIA ICT Risk Guidelines** — programme outputs feed into the annual ICT Risk Return.

Specific commitments:

1. **No credential capture.** Where a simulated landing page presents a login form, only the event ("credential submitted: true") is recorded. Submitted usernames and passwords are discarded server-side and never written to disk or logs.
2. **Minimal personal data.** Records retained per recipient are: name, e-mail, department, campaign ID, and event state (sent / opened / clicked / submitted / reported).
3. **Retention.** Per-individual click data: 12 months. Aggregate departmental trend data: 5 years.
4. **No public shaming.** Individual results are visible only to the Head of ICT and the relevant line manager, and only after three failed campaigns in a rolling 12-month window.
5. **No disciplinary action** arising from a single simulation failure. Repeated negligence after coaching is dealt with under the existing HR performance framework — not under this programme.
6. **Staff notice.** A paragraph (Annex C) will be added to the staff handbook and circulated, advising that the Company conducts simulated phishing exercises for training purposes. Individual campaigns themselves remain unannounced, as is industry practice.
7. **Vulnerable-staff opt-out.** HR will provide ICT, before each campaign, with a list of staff on bereavement, medical, or maternity leave who must be excluded.

## 5. Costs

| Item | Estimated annual cost |
|---|---|
| Look-alike domain registration | ZMW 400 |
| Internal Linux VM (existing infrastructure) | nil incremental |
| SMTP relay (low-volume tier) | nil to ZMW 2,500 |
| Staff time (ICT Assistant — design, build, run) | absorbed |
| **Total** | **< ZMW 3,000** |

## 6. Risks of NOT proceeding

- Continued blind exposure to the leading cause of breaches in the sector.
- Audit and regulator findings citing absence of human-risk controls.
- In the event of a real successful phish, inability to demonstrate that the Company exercised reasonable care.

## 7. Risks of proceeding (and mitigations)

| Risk | Mitigation |
|---|---|
| A staff member feels targeted or harassed | No naming in reports; opt-out list; learning landing page is supportive in tone |
| A simulation triggers a real incident-response while a real attack is in progress | Pre-send notification to SOC / ICT on-call; documented kill-switch |
| Look-alike domain is later weaponized by a real attacker | Domain registered in {your organisation}'s name, renewed annually, monitored |
| Mis-classification of a simulation as a real breach (false positive in regulatory reporting) | All simulation IPs and headers documented; SOC playbook updated |

## 8. Authorizations requested

By signing below, the undersigned authorize the ICT Department to operate the CyberSense programme on the terms set out above, effective from the date of last signature.

| Role | Name | Signature | Date |
|---|---|---|---|
| Managing Director | __________________ | __________________ | ____ / ____ / 2026 |
| Head of ICT | __________________ | __________________ | ____ / ____ / 2026 |
| Head of Human Resources | __________________ | __________________ | ____ / ____ / 2026 |
| Head of Internal Audit (noted) | __________________ | __________________ | ____ / ____ / 2026 |
| Data Protection Officer (noted) | __________________ | __________________ | ____ / ____ / 2026 |

---

**Annexes**
- Annex A: Programme Scope and Operations Document (see `02_scope_and_operations.md`)
- Annex B: Data Protection Impact Assessment summary (see `03_dpia.md` — to be produced)
- Annex C: Staff Handbook paragraph (see `04_staff_notice.md`)
