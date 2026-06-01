# CyberSense LMS — design and phased plan

CyberSense expands from "phishing-simulation platform" to
"phishing-simulation **plus** security-training platform". The two halves
share recipients/learners, share the audit log, share the operator UI,
and complement each other: a simulation that exposes a knowledge gap
auto-enrols the affected staff in the right course.

This document describes the target system and the phased path to ship it.
**Nothing here is built yet.** Phase A is the proposal for the next
turn; Phases B–E follow.

---

## 1. Why this matters (the value story)

| Today | After the LMS lands |
|---|---|
| You can simulate a phish and see who clicked | You can simulate a phish, see who clicked, and **automatically assign them the relevant 5-minute course** |
| Reports show "27% of Finance clicked" — but the operator manually figures out what to do next | Reports include "27% clicked → 23 staff enrolled in Phishing 101 → 18 completed → re-test scheduled for 30 days" |
| The platform produces metrics | The platform produces *outcomes* |

This is the single biggest differentiator vs Gophish-like tools: it moves
the product from *measurement* to *behaviour change*.

---

## 2. Concepts (the new data model)

```
                       ┌────────────────────────┐
                       │ Course                 │
                       │  - title, slug         │
                       │  - description         │
                       │  - category            │
                       │  - difficulty          │
                       │  - estimated_minutes   │
                       │  - pass_threshold      │
                       │  - published           │
                       └──────────┬─────────────┘
                                  │ 1..n
                                  ▼
                       ┌────────────────────────┐
                       │ Lesson                 │
                       │  - order_index         │
                       │  - title               │
                       │  - kind: article |     │
                       │          video |       │
                       │          quiz |        │
                       │          exam          │
                       │  - body (markdown)     │
                       │  - video_url           │
                       │  - required (bool)     │
                       └──────────┬─────────────┘
                                  │ 1..n (only when kind ∈ {quiz, exam})
                                  ▼
                       ┌────────────────────────┐
                       │ Question               │
                       │  - text                │
                       │  - kind: single |      │
                       │          multi |       │
                       │          text          │
                       │  - explanation         │
                       └──────────┬─────────────┘
                                  │ 1..n
                                  ▼
                       ┌────────────────────────┐
                       │ Option                 │
                       │  - text                │
                       │  - is_correct (bool)   │
                       └────────────────────────┘

                       ┌────────────────────────┐
                       │ Target (existing)      │  ← reuse: a person is
                       │  - email, name, dept   │     both a phish target
                       │  - excluded            │     AND an LMS learner
                       └──────────┬─────────────┘
                                  │ n..n via:
                                  ▼
                       ┌────────────────────────┐
                       │ Enrolment              │
                       │  - target_id, course_id│
                       │  - assigned_at         │
                       │  - assigned_by         │
                       │  - due_at              │
                       │  - completed_at        │
                       │  - score (0-100)       │
                       │  - status              │
                       └──────────┬─────────────┘
                                  │ 1..n
                                  ▼
                       ┌────────────────────────┐
                       │ LessonProgress         │
                       │  - enrolment_id        │
                       │  - lesson_id           │
                       │  - started_at          │
                       │  - completed_at        │
                       │  - score               │
                       │  - attempts            │
                       └────────────────────────┘
```

Key decisions baked in:
- **A learner = a Target.** No separate `Learner` model. A person is one row in the system whether they're being phished or trained.
- **Order is explicit** (`order_index`) — lessons play in a defined sequence.
- **Quiz and Exam share the same machinery.** An exam is just a quiz with `pass_threshold > 0` set on the parent course and `max_attempts` constrained on the lesson. No second model.
- **Enrolment carries the audit trail** — who assigned what, when, with what deadline, and how the learner did.

---

## 3. UI surfaces

### 3.1 Operator side (admin UI you already know)
- `/admin/courses` — list, create, edit, publish/unpublish
- `/admin/courses/<id>` — course detail, lesson list, drag-to-reorder
- `/admin/courses/<id>/lessons/new` — add a lesson, pick kind
- `/admin/courses/<id>/enrolments` — who's enrolled, progress, scores, send reminders
- `/admin/courses/<id>/report` — completion rates, average scores, per-department, exportable PDF (reusing the report pipeline we already have)

### 3.2 Learner side (NEW — a separate, simpler UI)
- `/learn` — the learner portal landing (light theme, mobile-first)
- `/learn/login` — magic-link sign-in (no password — learner gets a one-click link in their assignment email)
- `/learn/courses` — "My assigned courses" with progress bars
- `/learn/courses/<id>` — the course page, list of lessons
- `/learn/courses/<id>/lessons/<n>` — the actual learning experience: read article / watch video / take quiz
- `/learn/profile` — their own completion history, certificates

The learner UI is **deliberately separate** from `/admin/` — different login flow, different navigation, different threat model. Operators don't accidentally see the learner view of their own staff data.

### 3.3 Manager side (Phase C)
- Heads of Department log in via the same learner portal but with a "manager" role on their `Target` row. They see their team's progress, no operator powers.

---

## 4. Lesson kinds — what each one does

### `article`
- Body is markdown rendered as HTML
- Optional file attachments (PDF, slides) hosted in `instance/lms_files/`
- Completion = scroll to the bottom + click "I've read this"

### `video`
- Embed via URL (YouTube/Vimeo/private host)
- Optional self-hosted upload to `instance/lms_videos/` (deferred — large-file storage is its own problem)
- Completion = video reaches >= 90% playback (browser-side, recorded server-side)

### `quiz`
- One or more `Question` rows
- Question kinds: `single` (radio, one correct), `multi` (checkboxes, ≥1 correct), `text` (operator marks manually, or exact-match)
- Shows correct answer + explanation immediately after each question — **learning mode**
- Score is computed but not gate-keeping. Learner can re-attempt freely.

### `exam`
- Same as quiz mechanically, BUT:
  - `pass_threshold` (e.g. 80%) must be reached
  - No answers/explanations shown until pass
  - Limited `max_attempts` (e.g. 3); after exhausted, manager intervention required
  - Completion of the course gated on passing the exam
- Generates a **certificate** on pass (PDF, named, with cert ID)

---

## 5. Progress, grading, certification

### Per-lesson progress
- `not_started` → `in_progress` → `completed`
- Operator never sees a lesson half-done lingering; the LearnerProgress row makes it explicit

### Per-course completion rule
- All `required=True` lessons completed AND, if exam exists, exam passed
- Score = average of all quiz/exam scores, weighted by lesson `order_index` or `required` (TBD; default = equal weight)

### Certificate
- PDF, generated via the existing WeasyPrint pipeline (we already added it for campaign reports)
- Contains: learner name, course name, score, completion date, certificate ID (UUID), org name (from `ORG_NAME` env)
- Verifiable: `/learn/verify/<cert_id>` shows a public "Yes, this certificate is valid" page (no PII beyond what's on the cert itself)

---

## 6. Integration with the phishing simulation side

This is where the LMS earns its keep:

| Trigger | Action |
|---|---|
| A campaign Result moves to `clicked` | Auto-enrol that Target in the course tagged for that template's lure type |
| A campaign Result moves to `submitted` | Auto-enrol in the *exam* course (higher consequence); set due_at = 7 days |
| A campaign Result moves to `reported` | No course assignment. Optionally: badge/recognition. |
| 3 fails in 12 months (existing People view threshold) | Auto-enrol in the "Awareness Foundations" full series; notify Head of ICT |

The mapping `template → course` is configured once by the operator
(`/admin/templates/<id>/edit` gets a new field `auto_enrol_course_id`).

This is the *outcome* loop. A simulation no longer just reports who
failed — it puts them in training and tracks whether they got better.

---

## 7. Phased plan

### Phase A — Foundation (next turn, ~1 day of work)

Ship gate: an operator can create one course with one article lesson and
one quiz lesson, enrol one Target, the Target can log in via magic link,
read the article, take the quiz, and finish the course.

| Task | Effort |
|---|---|
| Models: Course, Lesson, Question, Option, Enrolment, LessonProgress, QuizAttempt | 2 h |
| `flask db-migrate` for the new tables | 30 min |
| Admin: course CRUD + lesson CRUD (article + quiz only) | 3 h |
| Admin: enrol a Target in a course (single-target picker) | 1 h |
| Learner portal: `/learn` blueprint with magic-link auth | 2 h |
| Learner: course view + lesson view + quiz taker | 3 h |
| Seed: one starter course "Phishing 101" with 2 lessons (1 article, 1 quiz) | 1 h |

### Phase B — Polish for production (1 week)

| Task | What |
|---|---|
| Video lesson kind | URL embed + completion tracking |
| Exam lesson kind | Pass threshold, attempt limits, gated completion |
| Certificate PDF + verification page | Reuse WeasyPrint pipeline |
| Bulk enrolment | "Assign to all of Finance" |
| Email assignment notifications | Operator-configured template |
| Auto-enrolment from phishing simulations | The wiring described in §6 |
| Learner progress page | Their dashboard |

### Phase C — Manager dashboards (3 days)

| Task | What |
|---|---|
| Manager role on User/Target | New column |
| Manager portal | Sees their team only |
| Reminder system | "Your team has 3 overdue courses" weekly digest |
| Department-level completion report (PDF) | New variant of the existing report pipeline |

### Phase D — Content quality (ongoing, but ~1 week effort)

| Task | What |
|---|---|
| Built-in course pack | Starter library of 5-6 cybersecurity courses — phishing, password hygiene, BEC, MFA, secure sharing, social engineering |
| Course import/export | YAML or JSON schema for sharing courses between deployments |
| Multilingual content | Bemba / Nyanja / French for learner-facing strings |

### Phase E — Industry-grade integrations (multi-week, often premium tier)

| Task | What |
|---|---|
| SCORM import | Industry standard packaged courses |
| LTI integration | Plug CyberSense into corporate LMS (Moodle, Canvas) |
| Spaced-repetition re-tests | Re-quiz at 30/60/180 days |
| Quiz analytics | Which questions are most-missed |
| Marketplace | Other orgs publish courses you can import |
| Mobile app (PWA) | Already mobile-friendly via the responsive admin CSS; PWA shell is a 1-day add |

---

## 8. Features worth considering that you didn't list

- **Single learning record per person across courses + phishing** — the People view already exists; extending it to include course history is a small change with big report value
- **Just-in-time learning** — when someone clicks a simulated phish, the *teaching landing page* becomes the first lesson of a course (already partially built; needs the link)
- **Microlearning format** — courses average 5–8 minutes; longer = abandoned. Build the UI to encourage short
- **Spaced repetition** — re-test a learner 30 days after they pass. Forgetting curve is real; one-and-done training is industry's biggest training failure
- **Compliance evidence pack** — quarterly PDF for the regulator showing "X% of staff completed mandatory awareness training within the year". This is a money-maker because it satisfies a real auditor checkbox
- **Anonymous quiz mode** — for self-paced exploration; no progress recorded
- **Course prerequisites** — Course B needs Course A complete first
- **Learning paths** — bundle 3–5 courses into a named track (e.g. "New starter security pack")
- **Question bank with reuse** — a Question can be reused across many quizzes; useful for randomised exams
- **Manager attestation** — for a regulated firm, the line manager confirms a team member has been trained. Manager signs off via a 1-click link
- **Audit-grade certificate** — cert ID + public verification page is what auditors actually want
- **Slack / Teams integration** — push course assignments into the channel the learner already uses
- **Anti-cheating, lite** — exam questions in randomised order; per-attempt question subset

---

## 9. What I am NOT going to build on the LMS side (boundary clarifications)

- **No reading-time tracking that's invasive** — completion = "I read this" button, not eye-tracking
- **No proctoring** — this is awareness training, not certification exams. Heavy proctoring is the wrong tone
- **No social features** — no comments, no forums, no learner-to-learner messaging. Adds moderation burden without proportional value
- **No content authoring tools that try to be Google Docs** — markdown + a preview is enough. Use Word, paste markdown.
- **No machine grading of free-text answers via AI** in the open-source core. The operator marks `text`-kind questions manually, OR uses exact-match. AI grading goes in the premium tier later when there's a real revenue model

---

## 10. One reasonable question first

Before I start building Phase A, the design above contains one decision
that's worth your input on:

**Learner authentication: magic link or password?**

- **Magic link** (recommended): operator clicks "Send invite" → learner gets an email with a one-click link → lands in their course. No password to remember. Standard for low-engagement learners. Industry-default for awareness LMSs.
- **Password**: learner sets a password on first sign-in, can return later. Higher friction, but the learner can come back to the catalogue without an email. Better for self-paced.

The magic-link path is what I'd build by default. Password adds 0.5 days
and a separate password-reset flow. We can ship magic-link in Phase A
and add password as a Phase B option.
