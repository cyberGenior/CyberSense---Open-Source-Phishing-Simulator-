## What this PR does

One or two sentences. What problem is solved, what behaviour changes.

## How it does it

Implementation summary. Architectural decisions worth noting. Anything
reviewers should pay close attention to.

## Testing

- [ ] `pytest tests/` passes locally
- [ ] If I changed the submit handler, the credential safety rail still holds (smoke test verifies)
- [ ] If I added functionality, I added or updated tests
- [ ] If I changed user-facing behaviour, I updated the relevant doc in `docs/`

## Design rules

By submitting this PR I confirm:

- [ ] My code does NOT introduce credential-value storage from simulated forms (see [CONTRIBUTING.md §Rule 1](../CONTRIBUTING.md))
- [ ] My code does NOT impersonate specific real-world brands in shipped content (see Rule 2)
- [ ] My code is not premium-tier SaaS-only functionality (see Rule 3)
- [ ] If I added a secret-handling code path, it fails loudly when the env var is missing (see Rule 4)

## Commit hygiene

- [ ] Commits are signed-off (`git commit -s`)
- [ ] Commit message follows Conventional Commits (e.g. `fix(scheduler): ...`)

## Related issues

Closes #...
Refs #...

## Anything else

Notes for the reviewer, deferred work, open questions.
