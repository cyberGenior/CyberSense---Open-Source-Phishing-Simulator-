# SMTP setup — sending from a "look-alike" address with real authentication

This document explains how to configure a Sending Profile so the **From** header
shown to staff is a deliberately look-alike address (e.g. `juliusm@zambire.co.zm`
or `juliusm@zamre-portal.co.zm`) while the actual SMTP authentication uses the
real account of the ICT Assistant running the programme.

---

## 1. Read this first — the line that must not be crossed

There are TWO different patterns people call "spoofing." One is legitimate
internal awareness testing. The other is a crime. Know which one you are doing.

| Pattern | From address | Legitimate? |
|---|---|---|
| **Look-alike on a domain you own** | `juliusm@zamre-portal.co.zm` (Zambia Re registered this domain itself) | ✅ Yes — standard practice |
| **Look-alike on a similar-but-unowned domain** | `juliusm@zambire.co.zm` (if `zambire.co.zm` is NOT owned by Zambia Re) | ❌ NO — this is impersonation. Mail will fail SPF/DMARC, and if `zambire.co.zm` belongs to someone else, you are sending mail in their name. |
| **Spoof of your own real domain** | `juliusm@zamre.co.zm` while authenticating as a different account | ⚠️ Only if M365/Gmail is configured to allow it (rarely). DMARC will usually reject. |

**Action item before the first send:** confirm with the Head of ICT that the
domain you plan to put in the From header is **registered to Zambia Reinsurance
PLC**. Get this in writing on the per-campaign launch sheet. If the domain isn't
registered yet — register it, set up DNS, then run the campaign. Do not run with
an unowned domain even "just for the test."

The look-alike pattern works because **most staff will not notice that
`zamre-portal.co.zm` is not `zamre.co.zm`** — that is exactly what the
training is teaching them to catch. You do not need to use a domain you don't
own to achieve the effect.

---

## 2. How CyberSense splits "From" and "Authenticate-as"

The `SendingProfile` model has these fields, deliberately separate:

| Field | What it does | Visible to recipient? |
|---|---|---|
| `from_address` | The `From:` header in the email | YES — this is the look-alike |
| `smtp_username` | The account that logs into your relay | NO |
| `smtp_password` | Password (or app password / API key) | NO |
| `smtp_host` / `smtp_port` | Where to connect | NO (mostly — appears in headers) |

So you can authenticate as `julius.mwanza@zamre.co.zm` (the real ICT Assistant)
to send mail that the recipient sees as coming from `it-helpdesk@zamre-portal.co.zm`.
Whether your relay allows this depends on the relay. See sections 3–5.

---

## 3. Option A — Microsoft 365 / Exchange Online (most likely for Zambia Re)

This is the typical setup if Zambia Re uses M365 for staff email.

### One-time setup (Tenant Admin)

1. **Add the look-alike domain to the tenant** as an *Accepted Domain*.
   - Admin Center → Settings → Domains → Add domain → `zamre-portal.co.zm`
   - Complete DNS verification (TXT record).
   - Set up SPF, DKIM, DMARC records (see section 6 — non-optional).
2. **Create a shared mailbox or licensed user on the look-alike domain**.
   - e.g. `it-helpdesk@zamre-portal.co.zm`.
3. **Grant the ICT Assistant's real account "Send As" rights** on that mailbox.
   - Recipients → Mailboxes → select the shared mailbox → Delegation → Send as.
4. **Enable SMTP AUTH** on the ICT Assistant's mailbox.
   - Active users → select user → Mail → Manage email apps → Authenticated SMTP: ON
   - SMTP AUTH is disabled by default in M365. You must enable it explicitly per user.
5. **Generate an App Password** for the ICT Assistant.
   - This requires MFA to be enabled on that account.
   - Profile → My account → Security info → App passwords.

### CyberSense Sending Profile values

| Field | Value |
|---|---|
| From address | `it-helpdesk@zamre-portal.co.zm`   ← look-alike |
| SMTP host | `smtp.office365.com` |
| SMTP port | `587` |
| STARTTLS | ✓ |
| SMTP username | `julius.mwanza@zamre.co.zm`   ← real account |
| SMTP password | (the app password, NOT the user's normal password) |

### Send a test

Use the **"Send test"** form on the Sending Profiles page in the admin UI. Send
to your own real `zamre.co.zm` mailbox first and confirm:
- It arrives in the inbox (not Junk).
- The From shows the look-alike address.
- The headers (View source / Show original) show DKIM=pass, SPF=pass, DMARC=pass.

If any of those fail, fix DNS before going wider.

---

## 4. Option B — Google Workspace

### One-time setup
1. Add `zamre-portal.co.zm` as a **secondary domain** in Workspace admin.
2. Configure SPF, DKIM, DMARC for that domain.
3. Create a "Send as" alias on the ICT Assistant's account
   (Gmail → Settings → Accounts → Send mail as → Add another email).
4. Enable 2-Step Verification on the account and create an **App Password**.

### CyberSense Sending Profile values

| Field | Value |
|---|---|
| From address | `it-helpdesk@zamre-portal.co.zm` |
| SMTP host | `smtp.gmail.com` |
| SMTP port | `587` |
| STARTTLS | ✓ |
| SMTP username | `julius.mwanza@zamre.co.zm` |
| SMTP password | (App Password — 16 characters) |

Note: Google Workspace can be strict about From: header mismatch. If you see
rejections, the cleanest fix is to make the look-alike a *send-as alias*
explicitly verified on the authenticating account.

---

## 5. Option C — Amazon SES (most flexible, lowest cost)

Best for "I want full control of the look-alike domain and don't want to
fight with M365/Workspace policies."

### One-time setup
1. AWS Console → SES → Verified identities → add `zamre-portal.co.zm` (domain).
2. Add the SPF + DKIM CNAME records SES gives you to your DNS.
3. Wait for verification.
4. Request production access (sandbox limits sending to verified addresses only).
5. Create SMTP credentials (SES → SMTP settings → Create SMTP credentials).

### CyberSense Sending Profile values

| Field | Value |
|---|---|
| From address | any address on the verified domain — e.g. `it-helpdesk@zamre-portal.co.zm` |
| SMTP host | `email-smtp.eu-west-1.amazonaws.com` (or your region) |
| SMTP port | `587` |
| STARTTLS | ✓ |
| SMTP username | the SES-generated SMTP username (NOT your AWS access key) |
| SMTP password | the SES-generated SMTP password |

SES will let you send from any address on a verified domain — so the From
can be `juliusm@zamre-portal.co.zm`, `treaty@zamre-portal.co.zm`,
`hr@zamre-portal.co.zm` — without per-address setup.

---

## 6. DNS records that MUST exist on the look-alike domain

Without these, modern mail servers will either drop your mail in Junk or
reject it outright (which makes for terrible campaign data — staff never
see the lure, but you don't realize it).

| Record | Purpose | Where the value comes from |
|---|---|---|
| **SPF (TXT)** | Tells receivers which IPs may send for the domain | Your relay vendor publishes the value (M365: `include:spf.protection.outlook.com`; Google: `include:_spf.google.com`; SES: `include:amazonses.com`) |
| **DKIM (CNAME × 2 or 3)** | Cryptographic signature | M365: Defender → Email & collab → Policies → DKIM → enable. Google: Apps → Settings for Gmail → Authenticate email. SES: gives you the CNAMEs directly. |
| **DMARC (TXT)** | Policy for receivers when SPF/DKIM fail | `_dmarc.zamre-portal.co.zm` → `v=DMARC1; p=none; rua=mailto:dmarc@zamre.co.zm` (start with `p=none` — monitoring only — then progress to `quarantine` once stable) |

Use `https://dmarcanalyzer.com/dmarc/dmarc-record-check/` or
`https://mxtoolbox.com/SuperTool.aspx` to verify each.

---

## 7. Realistic look-alike patterns staff fail to spot

Once the look-alike domain is set up, here are the inconsistencies the
campaign should test. Listed in order of how often staff actually miss them:

| Trick | Example (Zambia Re) | Typical detection rate |
|---|---|---|
| Hyphen insertion | `zamre-portal.co.zm` vs `zamre.co.zm` | ~30% catch on first sight |
| Letter substitution (rn → m, l → I) | `zarnre.co.zm`, `zamlre.co.zm` | ~10% |
| TLD swap | `zamre.com` vs `zamre.co.zm` | ~25% |
| Subdomain illusion | `zamre.support-helpdesk.com` (real domain is `support-helpdesk.com`) | ~5% |
| Display-name forgery | `From: "Julius Mwanza" <attacker@randomhost.ru>` — display name is fine, the address is not | ~3% |
| Homoglyph (Cyrillic) | `zamrе.co.zm` (the 'e' is U+0435) | <1% |

Year 1 should focus on the first three — they cover ~80% of real-world phish
that reach Zambia Re inboxes.

---

## 8. Headers the email should ALWAYS include (built into CyberSense)

For incident-response sanity, every simulated email sent by CyberSense
includes the header `X-CyberSense-Simulation: true`. If the SOC or a
forwarded report ever inspects an email's headers, this header confirms
that the message originated from the awareness programme — not from a real
attacker. **Do not remove this.** It is the difference between "training
exercise" and "potential incident" in any forensic investigation.

You can see this in [cybersense/mailer.py](../cybersense/mailer.py) — the
header is added in the `send()` function.
