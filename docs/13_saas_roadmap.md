# Going public — the SaaS-then-open-source roadmap

This document is the plan for taking CyberSense from "an internal tool that
{your organisation} uses" to "a public service that anyone can register for, with the
code eventually open-sourced". Read it before any multi-tenant code is
written — the cost of doing this in the wrong order is high.

The reader is the **Operator** (you) deciding scope; the audience for the
finished thing is **other ICT teams** at other Zambian / regional firms,
and individuals who want to test themselves or their families.

---

## 1. The honest scope statement

| Dimension | Current state | Target state |
|---|---|---|
| **Tenancy** | One tenant ({your organisation}) | Many tenants, each isolated |
| **User model** | One admin, created on first boot | Self-signup; each tenant has owner / operator / viewer roles |
| **Branding** | Hardcoded {your organisation} green + your-org-portal.example.com | Configurable per tenant |
| **Email sending** | One operator picks a sending profile | Tenant-verified domain + per-tenant rate limits + abuse review |
| **Hosting** | Laptop + Cloudflare quick-tunnel | Cloud VM + named tunnel + monitoring |
| **Legal** | One signed memo + draft DPIA for {your organisation} | Terms of Service + Privacy Policy + Acceptable Use Policy + per-tenant DPIA template |
| **Cost recovery** | None (internal tool) | Donations? Subscription? Open-source self-host? |
| **Distribution** | One Docker container | Same Docker image, hosted by you (SaaS) + later published on GitHub (self-host) |

**Estimated effort** to first public alpha (10 tenants, manual approval, no
billing): **3–4 weeks of focused work**.
**Estimated effort** to publishable open-source release: **+1 week** after
SaaS works, mostly polish + docs.

---

## 2. The four risks I want you to think about FIRST

These are non-negotiable. Each blocks the public launch.

### Risk 1 — Abuse: your platform becoming phishing-as-a-service

The whole point of CyberSense is to send convincing fake-phishing emails.
The same machinery, in the hands of an actual phisher, sends actual phish.
Without controls, anyone who registers can:

- Type "From: ceo@somebank.co.zm" and send to that bank's customer list
- Use a look-alike domain to deceive recipients who never consented
- Send mass spam through your hosting IP, blacklisting it for everyone

**Mitigations** (all must exist before public registration opens):

| Control | What it does |
|---|---|
| **Domain ownership verification** | Before a tenant can put `From: anything@example.com`, they must prove they own `example.com` via DNS TXT record or DKIM challenge |
| **Recipient-list verification** | Recipients must either be on a verified domain the tenant owns, OR each individually confirm receipt via an opt-in email |
| **Manual onboarding review** | New tenant registrations require a human (you) to approve before they can send. No exceptions in the first 6 months. |
| **Per-tenant send caps** | 100 emails/day for new tenants; raise after manual review |
| **Outbound IP isolation** | Use Amazon SES with per-tenant identities, not a shared SMTP server — one bad tenant's emails are sent from their own SES identity, not your shared IP |
| **Abuse reporting endpoint** | Every CyberSense email has a header `X-CyberSense-Tenant: <id>` so an aggrieved recipient can report and you can suspend the tenant in minutes |

Without these, your CyberSense instance is on real-time blocklists within ~30 days of going public.

### Risk 2 — Legal: you become a data processor with obligations

The moment a tenant uploads their staff's email addresses, *you are a data
processor* under the Zambian Data Protection Act 2021 (and similar laws if
the tenant is outside Zambia). That means:

- You need a **Data Processing Addendum** (DPA) — a contract every tenant signs that defines your obligations to protect their data
- You need a **breach notification process** — 72 hours under DPA 2021 s.47 if there's a data incident
- You need a **subject-access-request flow** — when a tenant's staff member wants to see what data is held about them, you must provide it
- Your audit log must show **per-tenant** activity (you do this today on a single-tenant basis; needs scaling)

Solving this costs **lawyer time, not code time**. Budget ZMW 15,000–30,000
for a Zambian commercial lawyer to draft Terms + Privacy + DPA + AUP. Do
not skip this — operating without contracts in place exposes YOU personally
under DPA 2021 s.69.

### Risk 3 — Hosting: laptop-as-platform doesn't scale past you

A laptop with a quick-tunnel works for you running campaigns on {your organisation}.
For 10 tenants, each launching one campaign a month, each with 20 staff,
that's at minimum:

- A small cloud VM (DigitalOcean / AWS Lightsail / Hetzner) — ~$10/month
- A real named Cloudflare tunnel on a domain you own (`cybersense.io` or similar) — ~$15/year
- Email-sending vendor (Amazon SES) — ~$0.10 per 1000 emails (effectively free at this scale)
- Monitoring (UptimeRobot free tier or similar) — free
- Backup destination (cloud storage) — free for the data volume

Total: **~$15/month** to host the first 10 tenants. You need to either:

- Pay for it yourself (acceptable for the first year if you're the operator)
- Charge tenants (~ZMW 100/month per tenant would cover hosting; would require billing infrastructure)
- Find a sponsor (e.g. an industry association, a foundation, a vendor's CSR fund)

### Risk 4 — Support: your phone rings

Once strangers depend on CyberSense, they have problems and they expect
answers. At 10 tenants you're spending ~1 day a week on support. At 100
you're spending all of it. You need either:

- A pricing model that lets you hire someone, OR
- An open-source model where users self-host and self-support (matches your stated direction), OR
- A "no support" policy clearly stated up front (acceptable for a free service but limits adoption)

---

## 3. The phased plan

Each phase has a "ship gate" — a small, demonstrable thing you can show to
yourself/management before starting the next phase.

### Phase 0 — Foundation (1 week)

**Ship gate:** the existing {your organisation} tenant works on a real cloud VM with
a named tunnel on a real domain, and there's a daily backup running.

| Task | Effort |
|---|---|
| Provision a small cloud VM (DigitalOcean droplet or equivalent) | 2 hours |
| Register a permanent domain (e.g. `cybersense.local` or `<yourname>.com`) | 30 min |
| Move the data volume to the VM, set up the named Cloudflare tunnel | 4 hours |
| Schedule daily backups + offsite copy to S3 / Spaces / Drive | 4 hours |
| Verify the existing functionality still works from the new home | 4 hours |

### Phase 1 — Multi-tenant data model (1 week)

**Ship gate:** you can create a second user, give them a new "tenant", and
the two tenants cannot see each other's data — verified by an automated
test.

| Task | Effort |
|---|---|
| Add `Organization` model (`id`, `name`, `subdomain`, `created_at`, `branding_json`) | 2 hours |
| Add `organization_id` column to: `User`, `Campaign`, `Group`, `Target`, `EmailTemplate`, `LandingPage`, `SendingProfile`, `Result`, `Event`, `AuditLog`. Nullable first, backfill to `org_id=1` ({your organisation}), then NOT NULL | 1 day |
| Update every query in `admin.py` to filter by `current_user.organization_id` | 1 day |
| Write a test that creates two orgs and asserts strict isolation | 4 hours |
| Update Operator Guide and DPIA template to be tenant-aware | 4 hours |

### Phase 2 — User self-registration (1 week)

**Ship gate:** a stranger can visit `https://cybersense.local/register`, sign
up with an email, verify it, and land in their own empty tenant.

| Task | Effort |
|---|---|
| `/register` route with form (email, organization name, password) | 4 hours |
| Email verification flow (token in email, click to confirm) | 4 hours |
| Password reset flow ("forgot password" link on login) | 4 hours |
| Account settings page (change email, change password, delete account, invite team members) | 1 day |
| Role-based access: `owner` (full), `operator` (everything except billing/team), `viewer` (read-only reports) | 1 day |
| Update `_ensure_default_user` flow — first-boot creates {your organisation} tenant; subsequent boots don't touch users | 2 hours |

### Phase 3 — Branding per tenant (1 week)

**Ship gate:** two tenants on the same instance see their own organisation
name, colour, and footer everywhere.

| Task | Effort |
|---|---|
| Replace every "{Your Organisation}" / "{your organisation}" string in templates with `{{ org.name }}` | 1 day |
| Replace `#0b3d2e` green with a per-org colour read from `branding_json` | 1 day |
| Replace `your-org-portal.example.com` with `{{ org.lookalike_domain }}` in templates | 4 hours |
| Per-org logo upload (or a CSS-grid square placeholder with their initials) | 4 hours |
| Audit the email-template library: the existing 9 templates are Zambia-Re-specific. Generic versions need writing (paired with the existing ones as "reinsurance industry pack") | 1 day |

### Phase 4 — Abuse prevention (the hardest week)

**Ship gate:** a new tenant cannot send a single email until they have
verified ownership of the domain in the From address.

| Task | Effort |
|---|---|
| Domain-ownership verification flow: tenant adds domain → CyberSense generates a TXT record → tenant adds to DNS → CyberSense polls for it | 1 day |
| Per-tenant SES identity creation (AWS API integration) | 1 day |
| Per-tenant send caps (default 100/day, raisable after manual review) | 4 hours |
| Manual approval queue for new tenants (admin-only `/admin/superadmin/pending` page) | 4 hours |
| Abuse reporting endpoint: `phish-report@cybersense.local` mailbox + a workflow to suspend the offending tenant | 1 day |
| `X-CyberSense-Tenant: <id>` header in every send | 30 min |

### Phase 5 — Legal + launch (variable)

**Ship gate:** Terms of Service + Privacy + AUP + DPA are signed by a
lawyer, live on the landing page, and every tenant agrees on registration.

| Task | Effort |
|---|---|
| Engage a Zambian commercial lawyer for Terms / Privacy / AUP / DPA | 1–2 weeks elapsed, your hours: 6 hours of meetings |
| Public landing page (separate from the admin UI) | 1 day |
| Registration form blocks until tenant ticks "I agree to ToS + AUP + DPA" with timestamp recorded | 4 hours |
| Cookie consent banner (depending on the jurisdictions you'll accept tenants from) | 2 hours |

### Phase 6 — Open source

**Ship gate:** GitHub repo public, README good, MIT or Apache 2 license,
someone other than you has self-deployed it successfully.

| Task | Effort |
|---|---|
| Strip all customer data from the repo, audit for secrets | 4 hours |
| Write a real README (you have everything you need in `docs/`) | 4 hours |
| Pick a license (MIT or Apache 2 are sensible) | 30 min |
| Strip the SaaS-only code (or feature-flag it) so self-hosters get a usable single-tenant app | 1 day |
| Publish + announce in the security-awareness community | 1 day |

---

## 4. Suggested order — what to actually do first

The temptation is to start Phase 1 (multi-tenant) immediately because it's
the obvious code work. Don't. The data-model migration is invasive — every
table changes — and rolling it back is hard. Do these first:

1. **Phase 0 first** — get to a stable cloud-hosted, named-tunnel, backed-up {your organisation} deployment. You'll spend the rest of the SaaS work iterating on it. If the foundation is wobbly, every later phase is harder.
2. **Then Phase 1** — but on a fresh branch, with the test for isolation written FIRST. The risk is one bad query that leaks data between tenants — that's the worst kind of bug because it's silent until someone sues.
3. **Phase 2 and 3 in parallel** — both small enough to interleave without confusion.
4. **Phase 4 alone, slowly** — abuse prevention is the highest-stakes work. Don't rush it. Open registration only after a friend who is not you has tried to abuse the test instance and failed.
5. **Phase 5 in parallel with everything** — start the lawyer conversation now. Legal turnaround in Zambia for commercial drafts is 2–4 weeks. You don't want to be coding for a month and then waiting another month for lawyers.

---

## 5. What I am NOT going to do without your explicit confirmation

Given the scope and risk above, here's what I will need a clear "yes,
proceed" on before I write the code:

- ☐ Cloud VM provisioned (Phase 0)
- ☐ Decision on hosting cost model (you pay / charge tenants / open-source self-host)
- ☐ Decision on the public domain (what's the URL strangers register at?)
- ☐ Engagement letter with a Zambian commercial lawyer
- ☐ AWS account set up (or another email-sending vendor chosen) with SES production access
- ☐ Acceptance that the existing 9 Zambia-Re-specific email templates will become a "reinsurance industry pack" and generic versions need writing

Until all six are in place, the right thing for me to do is **stay
single-tenant {your organisation} and polish what's there**. Going multi-tenant
prematurely creates a half-done thing that's worse than either single-tenant
or fully multi-tenant.

---

## 6. The honest recommendation

If I were you, I'd do this:

1. **This month** — run Phase 1 of the actual awareness programme on {your organisation}. Get real data. Validate that the product solves the problem before generalising it.
2. **Next month** — Phase 0 (move to cloud) + start the lawyer conversation.
3. **Month 3** — Phase 1–3 (multi-tenant + signup + branding).
4. **Month 4** — Phase 4 (abuse prevention) + Phase 5 (legal).
5. **Month 5** — soft launch to 5 hand-picked tenants you trust.
6. **Month 6** — open registration with manual review.
7. **Month 9–12** — open source.

This is achievable. It's also nine months. Saying that honestly because the
worst possible outcome is rushing it and either (a) leaking one tenant's
data to another, or (b) having your IP blacklisted because someone abused
the platform, or (c) being personally sued under DPA 2021 because you sent
emails without a DPA in place. Any of those ends the project.

---

## 7. Where to start, today

Either of these is the right "first step":

- **Path A (operations)** — set up daily backups (already done in this turn), then run the first real {your organisation} campaign so we have production data to architect against.
- **Path B (architecture)** — write a one-page proof-of-concept Organization model + isolation test on a branch, just to validate the migration shape. No production change.

Tell me which when you're ready.
