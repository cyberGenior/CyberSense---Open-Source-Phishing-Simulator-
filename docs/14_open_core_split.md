# Open core split — what's free, what's premium

CyberSense ships as a **free, self-hosted, single-tenant** application
under AGPL-3.0-or-later. That's everything in this repository.

A **commercial premium tier** sits on top of the open core: extra modules
that aren't in the public repository and are licensed separately. This
document explains exactly where the line is drawn and why.

---

## Why open core?

There are three honest reasons to do this:

1. **Mission first** — security awareness shouldn't be a luxury for
   well-funded organisations. A small ICT team at a small Zambian firm
   should be able to run a credible programme without paying anyone.
   That's what the free core is for.

2. **Sustainability** — running a SaaS, doing legal compliance for
   100 tenants, providing support, and stopping the platform being used
   for actual phishing are all expensive operational work. Premium
   tier revenue funds the people who do them.

3. **Stronger commons** — the AGPL means anyone who improves the core
   has to share their improvements. The premium tier doesn't pull
   functionality OUT of the core; it adds functionality on top that
   wouldn't be built at all if there were no commercial model.

We don't take away features. We don't withdraw functionality from older
versions. The core is committed to never going backwards.

---

## The open core (everything in this repo)

| Capability | In free core? |
|---|---|
| Campaign engine — schedule, send, track | ✅ |
| Per-recipient stagger across a send window | ✅ |
| Open / click / submit / report tracking | ✅ |
| Sample email-template library (8 generic + 1 starter) | ✅ |
| Sample landing-page library (4 + 1 starter) | ✅ |
| Template + landing page authoring inside the admin UI | ✅ |
| Per-campaign report view with date/metric layout | ✅ |
| CSV export of every result row for Internal Audit | ✅ |
| People view — per-recipient cumulative risk score | ✅ |
| Follow-up workflow — non-clicker re-targeting | ✅ |
| Group management with HR opt-out list integration | ✅ |
| Sending profile management (M365 / Workspace / SES / SMTP) | ✅ |
| Authentication, forced first-login password change | ✅ |
| Audit log of operator actions | ✅ |
| Kill-switch CLI command | ✅ |
| Backup + restore + safety snapshot CLI commands | ✅ |
| Docker + Cloudflare Tunnel deployment | ✅ |
| In-app documentation viewer (`/admin/docs`) | ✅ |
| Governance templates (authorisation memo, DPIA, staff notice) | ✅ |
| **Architectural safety rail — no credential values stored** | ✅ |

Everything above is yours under AGPL-3.0. Self-host, modify, redistribute —
subject to the AGPL's source-sharing requirement.

---

## Premium (sold separately)

| Capability | Why premium? |
|---|---|
| **Multi-tenant SaaS hosting** | Operating a public multi-tenant instance requires abuse prevention infrastructure, manual review of new tenants, hosting cost recovery, and 24/7 support. None of that is a single git repo — it's an operational programme. We sell that as a hosted service. |
| **SSO / SAML / OIDC integration** | Enterprise SSO involves per-customer configuration work and integration testing across vendors (Entra ID, Okta, Auth0, Google Workspace). |
| **MFA on the admin UI (TOTP / WebAuthn)** | Sensitive enough to belong with the SSO module rather than the small-team self-host scenario. |
| **Scheduled PDF report generation** | Generates a polished branded PDF report (per-campaign or quarterly) on a schedule and emails it to executives. |
| **Industry-specific template packs** | Banking, healthcare, university, government, manufacturing, NGO. Each pack: ~10 templates + 5 landing pages + a quarterly cadence playbook + role-mapped target lists. |
| **Outlook "Report Phish" add-in** | A custom Office add-in (manifest + admin-centre deployment) that adds a button in Outlook to forward suspicious emails to your phish-report mailbox in one click. Closes the loop on auto-detection of `reported` status. |
| **IMAP auto-polling of phish-report mailbox** | Removes the manual step of marking results as `reported` — the system reads the mailbox itself and tags the corresponding campaign row. |
| **API tier 2 + 3** (full CRUD via REST + Webhooks) | The free core ships read-only CSV export. The premium tier adds write API, webhooks to Slack/Teams when a Result moves to `reported`, and a versioned REST contract. |
| **Priority support — same-business-day** | The free core has best-effort community support via GitHub. The premium tier has same-business-day email response and a named contact. |
| **Compliance assistance** | Per-customer help filling in the DPIA, customising the authorisation memo to local regulator language (PIA, Bank of Zambia, etc.), and producing the annual audit submission. |

---

## What we will never put in premium

Hard commitments:

- **Anything in the current open-source core.** It does not move out.
- **Anything that would gate the credential-storage safety rail behind a
  paid feature.** The "no credentials ever stored" promise applies
  equally to free and premium installations.
- **Reading or processing customer data** for any purpose other than
  delivering the service the customer paid for. We will not aggregate
  customer click-rate data into anonymous "industry benchmarks" or sell
  it for ML training.
- **Telemetry beaconing from the open-source core.** If you self-host,
  nothing phones home. The premium tier may collect operational metrics
  for SaaS-tier customers; that's distinct.

---

## How the premium modules are distributed

For premium customers, distribution is via:

- A private Git registry (per-customer) containing the premium modules
- A signed Docker image variant (`cybersense-premium:vX.Y.Z`) layering the
  premium modules onto the open-core image
- A license key the operator pastes into the admin UI to unlock the
  premium features within the running instance

The premium modules are NOT in this public repository. If you find
references to them in the code, those are extension points (Flask
blueprints registered conditionally on the presence of a premium
package). The extension points themselves are open source.

---

## Pricing model

To be set when the premium tier launches. Likely shape:

- **Open core**: free forever
- **Premium hosted (SaaS)**: per-user-per-month
- **Premium self-host**: annual licence per organisation
- **Compliance assistance + support**: hourly or retainer

Customers will be able to switch between hosted and self-host without
data lock-in — premium modules are designed to add to, not replace, the
open core.

Detailed pricing will be on the project website at launch.

---

## Frequently asked questions

**Q: Can I take the open core, add my own premium-equivalent features,
and resell it?**

Yes — that's exactly what AGPL-3.0 permits, provided you publish your
modifications to anyone using the service. If you'd rather not, a
commercial licence is available that removes the AGPL obligation.

**Q: Is the premium tier ever going to be open-sourced?**

The plan is yes, on a delay. Each premium module would convert to AGPL
~3 years after first release. This isn't a binding promise; it's the
direction we're working in. The commercial period is what funds the
people building the next module.

**Q: Will my self-hosted instance work forever, or do you have a kill
switch?**

No kill switch. There is no phone-home in the open core. We can't turn
your self-hosted instance off even if we wanted to — by design.

**Q: I'm a Zambian non-profit / school / hospital with no budget. Can I
get premium for free?**

Yes. Email us with a one-paragraph description of who you are and what
you need. We will not let budget be the reason an organisation doesn't
run awareness training.

**Q: What's the legal entity behind the premium tier?**

**CyberSense Zambia** publishes both the open-source core and the
premium tier. The open-source core is maintained by the contributor
community via the public repository; the premium tier is operated by
CyberSense Zambia under separate commercial terms.

For commercial-licence enquiries:
**juliusmwashibulukwa12@gmail.com** &middot; subject prefix `[CYBERSENSE-COMMERCIAL]`.

---

## Mapping today's roadmap to free vs premium

For each Phase in [docs/13_saas_roadmap.md](13_saas_roadmap.md):

| Phase | Free or premium? |
|---|---|
| Phase 0 — cloud VM + backups + named tunnel | Documentation in free core; ops you do yourself |
| Phase 1 — multi-tenant data model | Free core (the architecture); premium hosts it for you |
| Phase 2 — self-registration | Premium (only relevant if you're running SaaS yourself) |
| Phase 3 — branding per tenant | Free core (configurable from day one) |
| Phase 4 — abuse prevention | Premium (it's operations more than code) |
| Phase 5 — legal + launch | Premium-tier service |
| Phase 6 — open-source release | This document is part of it |

The free core is the platform. The premium tier is the operational and
governance machinery that lets you run it AS a service for others. If
you're running it for your own organisation only, you'll never need the
premium tier.
