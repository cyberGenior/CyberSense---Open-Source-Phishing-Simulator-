# Security policy

CyberSense is security software. CyberSense Zambia takes vulnerability
reports seriously.

Before reading this policy, please also read
[DISCLAIMER.md](DISCLAIMER.md) — reports of *misuse* (someone using
CyberSense outside its intended scope) go through the same channel as
vulnerability reports and are handled with equivalent priority.

---

## Supported versions

| Version | Supported |
|---------|-----------|
| `main` branch | yes |
| Latest tagged release | yes |
| Previous tagged release | best-effort |
| Earlier | no |

While the project is pre-1.0, the main branch and the latest tagged
release are the only versions actively maintained.

---

## Reporting a vulnerability

**Do NOT open a public GitHub issue for security problems.** A public
issue alerts attackers to the vulnerability before there's a fix.

Instead, please use **GitHub's private security advisory mechanism**:

1. Go to https://github.com/cyberGenior/CyberSense---Open-Source-Phishing-Simulator-/security/advisories/new
2. Submit a draft advisory with details

If that channel is unavailable, email the maintainer at:

```
juliusmwashibulukwa12@gmail.com
```

Subject prefix: `[CYBERSENSE-SECURITY]`. Use PGP if you have the
maintainer's public key (published on the
[@cyberGenior](https://github.com/cyberGenior) GitHub profile when
available); otherwise plain email is acceptable for the initial report
and we can move to encrypted channels for follow-up.

---

## What to include

A good vulnerability report contains:

- A clear description of the problem
- Steps to reproduce, ideally with a minimal proof-of-concept
- The version / commit-SHA you tested against
- Your assessment of impact (what an attacker can do)
- Any suggested mitigation if you have one
- Whether you'd like to be credited in the eventual fix announcement

---

## What we commit to

- Acknowledge your report within **3 working days**
- Provide an initial assessment within **7 days** — whether we agree it's a vulnerability, severity rating, and a rough timeline
- For confirmed BLOCKER-class issues, ship a fix within **30 days**
- For confirmed IMPORTANT-class issues, fix in the next scheduled release
- Credit you publicly when the fix lands (unless you prefer anonymity)
- Not pursue legal action against good-faith researchers (see "safe harbour" below)

---

## In-scope vulnerabilities

- Authentication / authorisation bypass on the admin UI
- Credential capture from simulated forms (this would be a foundational
  break of the project's design rule — please report immediately)
- CSRF on state-changing admin endpoints
- SSRF, SSTI, SQL injection
- Privilege escalation between user roles (when multi-tenant lands)
- Persistent XSS in any admin or landing page
- Exposed sensitive data (database file, audit log, configuration secrets) via the web
- Information disclosure that reveals other tenants' data
- Path traversal in the docs viewer or anywhere else file-system access is involved
- Container escape or privilege escalation in the Docker image
- Any cryptographic issue (weak hashing of operator passwords, predictable session tokens, etc.)

---

## Out of scope

Reports of these are appreciated but generally won't qualify as security
vulnerabilities under this policy:

- Theoretical denial-of-service requiring attacker control of the network
- "Possible click-jacking" without a concrete attack
- Missing security headers without a demonstrable exploit
- Self-XSS that requires the user to paste a payload
- Issues in dependencies that don't actually affect CyberSense (we monitor
  dependencies separately via Dependabot)
- Phishing / social engineering of operators themselves (CyberSense is
  literally a phishing tool — operators are expected to be phishing-aware)
- Recommendations to switch to a different framework or language
- The fact that operators can write malicious templates if they choose
  (operators are the trusted party; if your threat model is "malicious
  operator", the answer is to not employ that person)

---

## Coordinated disclosure

Default: we publish a security advisory on GitHub the same day the fix
ships, crediting the reporter. The advisory typically explains the
vulnerability, its impact, the fix, and the workaround for operators who
can't upgrade immediately.

If you have specific timing constraints (you're presenting research at a
conference, etc.), tell us in the initial report and we'll coordinate.

---

## Safe harbour

CyberSense considers security research conducted in good faith — including
testing against your own self-hosted instance, or against a deliberately
provided test environment — to be authorised. We will not pursue legal
action against researchers who:

- Test only against environments they own or have permission to test
- Avoid privacy violations, destruction of data, and interruption of service
- Disclose responsibly via the channel above
- Give us a reasonable window to remediate before public disclosure

This safe-harbour statement does NOT authorise testing against
CyberSense deployments operated by third parties — those are the third
party's systems and you need their permission separately.

---

## Architectural commitments we will defend

These are the project's foundational design rules. We will treat any
implementation gap that allows them to be violated as a security
vulnerability:

1. **No credential value is ever stored.** The submit handler reads only
   the names of POST'd form fields, never the values. This is enforced in
   code AND verified by the smoke test.

2. **No third-party brand impersonation in shipped content.** The sample
   templates do not impersonate specific real organisations.

3. **Operator authentication is non-trivial.** Default-on safeguards
   include forced first-login password change, scrypt hashing,
   `Secure`/`HttpOnly`/`SameSite=Lax` session cookies, CSRF protection on
   every state-changing endpoint.

4. **Phish-endpoint exposure is minimal.** The public endpoints
   (`/t/<rid>`, `/c/<rid>`, `/r/<rid>`) accept only what they need: a
   recipient ID, optional form data (whose values are discarded), and
   nothing more.

If you find a way around any of these, please report.

---

## Hall of fame

Security researchers who have responsibly reported vulnerabilities will
be listed here with their consent.

*(empty — no reports yet)*
