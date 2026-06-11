# Contributing to CyberSense

Thank you for your interest. CyberSense exists because awareness training
shouldn't be a luxury for big organisations — please help keep it that way.

CyberSense is maintained by **CyberSense Zambia**. The initial maintainer
is Julius Mwashibulukwa (juliusmwashibulukwa12@gmail.com,
[@cyberGenior](https://github.com/cyberGenior) on GitHub).

This document covers the rules. Read it before opening a pull request.
Also read [DISCLAIMER.md](DISCLAIMER.md) — by contributing you confirm
your contribution will not facilitate any use that exceeds the scope
described there.

---

## What we accept

- Bug fixes — anywhere in the codebase
- Performance improvements that don't compromise the safety rails (see below)
- New email-template / landing-page samples for industries we don't cover yet
  (legal, NGO, healthcare, manufacturing, university, banking — generic templates only, see §3)
- Documentation improvements (typos, clarifications, translations into local languages)
- Test coverage — there is one smoke test today; more are very welcome
- Accessibility and mobile-responsiveness fixes
- CI / dev-tooling improvements

## What we don't accept

These are not stylistic preferences; they're the project's design rules.
Pull requests that cross any of these will be closed.

### Rule 1 — No credential-value capture

The submit handler in [`cybersense/blueprints/phish.py`](cybersense/blueprints/phish.py)
reads only the *names* of POST'd form fields, never their values. The
[smoke test](tests/test_smoke.py) asserts a canary password never appears
in any database column. **PRs that change this behaviour are out of scope.**
This applies even to "optional, off by default" features — the safety rail
is the project's foundational promise.

### Rule 2 — No third-party brand impersonation in shipped content

Sample templates and landing pages in this repo must not impersonate
specific real brands (e.g. specific banks, government agencies, named
software vendors). Generic patterns ("your IT department", "a vendor",
"a broker") are fine; specific real names are not.

Operators using the software for their own organisation's awareness
training may use their own brand's likeness — that is their decision and
not in the public repo.

### Rule 3 — No "phishing-as-a-service" features

The core ships as a single-tenant tool you self-host. Multi-tenant SaaS
hosting and the abuse-prevention machinery that comes with it
(domain-ownership verification, per-tenant rate limits, abuse review) are
deliberately scoped to the premium/commercial tier — because operating
them responsibly requires real operational presence, not just code.

If you want to build SaaS yourself on this codebase: that's allowed under
the AGPL. We just won't merge SaaS-only convenience code into the core.

### Rule 4 — No SECRET_KEY-equivalent fallbacks

Any new code that requires a secret value (encryption key, signing
secret, etc.) must fail loudly when the env var is missing in production.
See [`cybersense/config.py`](cybersense/config.py) for the existing pattern.

---

## Development setup

```bash
git clone https://github.com/cyberGenior/CyberSense---Open-Source-Phishing-Simulator-.git
cd CyberSense---Open-Source-Phishing-Simulator-
python -m venv .venv
source .venv/bin/activate    # PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
flask --app cybersense.app:create_app db-init
flask --app cybersense.app:create_app run --debug
```

Or via Docker (matches production layout):

```bash
docker compose up -d --build
```

---

## Running the tests

```bash
pytest tests/
```

The smoke test verifies the full pipeline:
- Pending send → background worker fires → status becomes `sent`
- Open pixel hit → status `opened`
- Click → status `clicked`
- Submit form (with canary password) → status `submitted` and canary
  asserted absent from every DB column
- Kill-switch returns 410 on phish endpoints

If your change touches the submit pipeline, the credential safety rail,
the scheduler, or any of the four states, that test must still pass —
and ideally you've added a new one for the case you're fixing.

---

## Code style

- Black for formatting (`pip install black; black cybersense/`)
- One Flask blueprint per concern
- Server-rendered HTML — no JavaScript framework
- Inline CSS in templates is currently accepted; a CSS-extraction PR is
  welcome and tracked as a known refactor
- Python 3.12+ syntax encouraged; deprecation warnings (e.g.
  `datetime.utcnow()`) are open issues anyone can take
- Type hints encouraged but not required everywhere

---

## Commit messages

Conventional Commits style is preferred:

```
feat(reports): add per-department PDF export
fix(scheduler): handle DST transition during a stagger window
docs(operator-guide): clarify M365 SMTP AUTH steps
chore(deps): bump Flask-WTF to 1.2.2
```

Atomic commits beat 1500-line "lots of changes" commits. If you're not
sure how to split a change, ask in the PR.

---

## Pull-request checklist

Before opening a PR:

- [ ] The smoke test passes (`pytest tests/`)
- [ ] If you touched the submit handler or the data model, you've added a
      new test covering the change
- [ ] If you added a new piece of functionality, you've added at least a
      brief note in `docs/`
- [ ] You haven't introduced `eval`, `exec`, `subprocess(shell=True)`,
      raw SQL with user input, or hardcoded credentials
- [ ] If you added a new dependency to `requirements.txt`, you've stated
      why in the PR description
- [ ] You've signed the Developer Certificate of Origin (see below)

---

## Developer Certificate of Origin (DCO)

By submitting a contribution to this project, you certify that you are
either the author of the contribution OR you have explicit permission to
contribute it under the project's license. Add this line to your commit
messages:

```
Signed-off-by: Your Name <you@example.com>
```

Use `git commit -s` to add it automatically. The CI will check that PRs
are signed.

---

## Reporting bugs

Open a [GitHub issue](https://github.com/cyberGenior/CyberSense---Open-Source-Phishing-Simulator-/issues/new)
with:

- What you expected to happen
- What actually happened
- Steps to reproduce
- Your environment (Docker version, Python version, host OS, browser if relevant)
- Any relevant log output (scrub passwords / secrets first)

For security issues, please follow the responsible-disclosure process in
[SECURITY.md](SECURITY.md) — **do not** open a public issue.

---

## Feature requests

Open a GitHub Discussion (or issue with the `enhancement` label) before
writing code, especially for anything that touches the data model or the
campaign-launch flow. We may have already considered it or be working on
it; we'd rather discuss the shape than receive a fully-built PR that has
to be rejected.

---

## Translations

The user-facing strings in templates and the operator guide are in
English. Translations into Bemba, Nyanja, Tonga, French, Portuguese, or
any other language relevant to your region are warmly welcomed. Open a
PR or a Discussion to coordinate.

---

## Maintainers

- **CyberSense Zambia** (publishing entity)
- **Initial maintainer:** Julius Mwashibulukwa &mdash; [@cyberGenior](https://github.com/cyberGenior) &mdash; juliusmwashibulukwa12@gmail.com

To join the maintainer team, demonstrate a few merged PRs and we'll
invite you.

---

## Code of Conduct

We follow the [Contributor Covenant Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct/).
By participating you agree to abide by its terms. Reports of unacceptable
behaviour go to the address in SECURITY.md.

---

## Licence of contributions

Contributions are licensed under the AGPL-3.0-or-later, matching the
project. By submitting a PR you agree your contribution is so licensed.
