"""Seed the database with the default starter content shipped with CyberSense.

Run this once after `flask db-init` on a fresh deployment. It is idempotent:
re-running will not duplicate rows.

Loads:
  - A "Local SMTP (dev catch)" sending profile pointing at 127.0.0.1:2525
    (intended to pair with tools/smtp_catcher.py for development).
  - A "Sample staff" group with five fictional generic targets.
  - 7 generic email templates + 1 commented starter sample.
  - 4 generic learning landing pages + 1 commented starter sample.

For production deployments, you typically run this once, then immediately
replace the sample sending profile + group with real ones via the admin UI.
"""
from pathlib import Path

from cybersense.app import create_app
from cybersense.models import (
    db, SendingProfile, Group, Target,
    EmailTemplate, LandingPage,
    Course, Lesson, Question, Option,
)


_HERE = Path(__file__).resolve().parent
TEMPLATES_DIR = _HERE / "cybersense" / "templates" / "phish"
LANDINGS_DIR = _HERE / "cybersense" / "templates" / "landing"


SAMPLE_TARGETS = [
    ("Alice",   "Smith",   "alice.smith@example.com",   "ICT",          "Engineer"),
    ("Bob",     "Jones",   "bob.jones@example.com",     "Finance",      "Accountant"),
    ("Carol",   "Davis",   "carol.davis@example.com",   "Operations",   "Coordinator"),
    ("David",   "Wilson",  "david.wilson@example.com",  "Sales",        "Account Manager"),
    ("Eve",     "Brown",   "eve.brown@example.com",     "HR",           "HR Officer"),
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def seed():
    app = create_app()
    with app.app_context():
        if SendingProfile.query.count() == 0:
            db.session.add(SendingProfile(
                name="Local SMTP (dev catch)",
                from_address="ict-helpdesk@your-org-portal.example.com",
                smtp_host="127.0.0.1",
                smtp_port=2525,
                use_tls=False,
            ))

        if Group.query.count() == 0:
            g = Group(name="Sample staff (replace before going live)")
            db.session.add(g)
            db.session.flush()
            for first, last, email, dept, pos in SAMPLE_TARGETS:
                db.session.add(Target(
                    group_id=g.id, first_name=first, last_name=last,
                    email=email, department=dept, position=pos,
                ))

        # Email templates (generic; ready for any deployment)
        wanted = [
            ("01 Password Expiry",
             "Action required: your account password expires in 24 hours",
             TEMPLATES_DIR / "01_password_expiry.html",
             "Easy · credential phish · baseline · ALL STAFF"),
            ("02 HR Salary Notice",
             "Salary review notice — {{ FirstName }}",
             TEMPLATES_DIR / "02_hr_salary_notice.html",
             "Easy · attachment-style lure · ALL STAFF"),
            ("03 Document Shared",
             "A document has been shared with you — please review",
             TEMPLATES_DIR / "03_document_shared.html",
             "Medium · generic file-share lure · ALL STAFF"),
            ("04 Vendor Invoice Escalation",
             "Urgent: Outstanding invoice escalation",
             TEMPLATES_DIR / "04_accountant_invoice.html",
             "Medium · vendor invoice + bank-detail change · FINANCE only"),
            ("05 Board Pack Pre-read",
             "Board pack pre-read — strictly confidential",
             TEMPLATES_DIR / "05_board_pack_preread.html",
             "Medium-Hard · executive confidentiality lure · HEADS/MGMT only"),
            ("06 CEO Salary Review (universal)",
             "2026 Salary Review — confidential",
             TEMPLATES_DIR / "06_ceo_salary_review.html",
             "Hard · CEO impersonation by display-name · ALL STAFF · requires "
             "named executive's written consent per campaign + look-alike "
             "domain From-address that you own"),
            ("07 CEO Salary Review — follow-up",
             "Re: 2026 Salary Review — still waiting",
             TEMPLATES_DIR / "07_ceo_salary_followup.html",
             "Hard · pressure follow-up to non-clickers from #06 · only to those "
             "who did not click the original · send 30–60 min after #06"),
            ("08 H1 Close Variance Walk",
             "H1 close — variance walk for Finance leads (Friday cutoff)",
             TEMPLATES_DIR / "08_h1_close_variance.html",
             "Medium-Hard · primed-audience Finance lure · boredom bait · "
             "FINANCE / CREDIT CONTROL / DEPT MGRS WITH P&L LINE · pair with landing 05"),
            ("09 Board Risk Paper Wording",
             "Re: June Board Risk paper — quick wording confirmation",
             TEMPLATES_DIR / "09_board_risk_paper.html",
             "Hard · primed-audience management lure · 'Re:' thread that doesn't exist · "
             "HEADS OF DEPT / EXCO · pair with landing 05"),
            ("10 Broker Treaty Query (BEC)",
             "Re: 2026/27 Aviation Hull — outstanding cedant queries before bind",
             TEMPLATES_DIR / "10_broker_treaty_query.html",
             "Hard · real-world reinsurer BEC pattern · fictitious broker "
             "(Liyangu Reinsurance Brokers Ltd) · SENIOR UNDERWRITING / HEAD OF "
             "TECHNICAL / CFO / REINS ACCOUNTING · pair with landing 06 (click-only)"),
            ("11 CFO Audit Queries",
             "Audit queries — need responses by 16:00 today",
             TEMPLATES_DIR / "11_cfo_audit_queries.html",
             "Hard · CFO display-name spoof · primed-audience Finance lure · "
             "FINANCE / REINS ACCOUNTING / IBNR analysts · REQUIRES the named "
             "CFO's written consent (md_consent checklist item) · pair with "
             "landing 05"),
            ("99 SAMPLE — Starter template",
             "Sample awareness exercise — please ignore",
             TEMPLATES_DIR / "99_sample_starter.html",
             "STUDY THIS · heavily commented · shows every template variable · "
             "copy this to start a new template · NOT FOR LIVE SENDS"),
        ]
        for name, subj, path, desc in wanted:
            if EmailTemplate.query.filter_by(name=name).first():
                continue
            db.session.add(EmailTemplate(
                name=name, subject=subj, html=_read(path), description=desc,
            ))

        # Landing pages
        wanted_landings = [
            ("01 Credential — Learning",
             LANDINGS_DIR / "01_credential_learning.html", True),
            ("02 Attachment — Learning",
             LANDINGS_DIR / "02_attachment_learning.html", False),
            ("03 Sign-in look-alike — Learning",
             LANDINGS_DIR / "04_m365_signin_learning.html", True),
            ("05 Document Review Portal — Learning",
             LANDINGS_DIR / "05_doc_portal_credential.html", True),
            ("06 Broker Portal click-only — Learning",
             LANDINGS_DIR / "06_broker_portal_clickonly.html", False),
            ("99 SAMPLE — Starter landing",
             LANDINGS_DIR / "99_sample_learning.html", True),
        ]
        for name, path, capture in wanted_landings:
            if LandingPage.query.filter_by(name=name).first():
                continue
            db.session.add(LandingPage(
                name=name, html=_read(path), capture_submit=capture,
            ))

        # LMS — starter course "Phishing 101"
        _seed_lms()

        db.session.commit()
        print("Seeded:",
              SendingProfile.query.count(), "profiles,",
              Group.query.count(), "groups,",
              Target.query.count(), "targets,",
              EmailTemplate.query.count(), "templates,",
              LandingPage.query.count(), "landing pages,",
              Course.query.count(), "courses.")


def _seed_lms():
    """Idempotent — adds Phishing 101 course only if not present."""
    if Course.query.filter_by(slug="phishing-101").first():
        return

    course = Course(
        title="Phishing 101",
        slug="phishing-101",
        description=("A 5-minute primer on what a phishing email looks like, "
                     "the three red flags that catch most of them, and what "
                     "to do when you see one."),
        category="cybersecurity",
        difficulty="beginner",
        estimated_minutes=5,
        pass_threshold=80,
        published=True,
        created_by="seed",
    )
    db.session.add(course)
    db.session.flush()

    article_body = (
        "## What is phishing?\n\n"
        "Phishing is when someone sends you a message — usually email — that "
        "pretends to be from a trusted source (your IT department, a bank, "
        "your CEO, a vendor) and tries to trick you into doing something: "
        "clicking a link, opening an attachment, replying with sensitive "
        "information, or typing your password into a fake page.\n\n"
        "It is the **single most common way** that organisations get "
        "compromised. Most ransomware attacks, most stolen-credentials "
        "events, and most business-email-compromise frauds start with one "
        "person clicking one email.\n\n"
        "## The three red flags that catch most phish\n\n"
        "Trained staff don't need to memorise every trick. They just need "
        "to recognise these three signals:\n\n"
        "**1. The URL doesn't match what the message claims.**\n"
        "Hover over any link before clicking. The address that pops up "
        "should match the brand the email claims to be from. "
        "*Microsoft sign-in pages are always on `login.microsoftonline.com`* "
        "— not `secure-microsoft-renewal.com` or `office365-portal.co`.\n\n"
        "**2. Urgency wrapped around an unusual ask.**\n"
        "*Your account expires in 24 hours.* *Pay this invoice before EOD.* "
        "*The CEO needs you to action this discreetly.* Real internal "
        "communications about your account come well in advance, from a "
        "named person, with the option to reply. Real urgency is rare; "
        "fake urgency is the most common phishing tactic.\n\n"
        "**3. A request to bypass your normal process.**\n"
        "*Just this once, send the wire to this different account.* *Skip "
        "the usual approval — it's urgent.* *Don't mention this to anyone "
        "until it's done.* Real business doesn't ask for shortcuts past "
        "the controls your organisation put in place to protect itself.\n\n"
        "## What to do when you see one\n\n"
        "1. **Don't click.** Don't tap. Don't open the attachment.\n"
        "2. **Forward the email** to your organisation's phishing-report "
        "mailbox. It only takes 20 seconds and it could save a colleague "
        "from falling for the same one.\n"
        "3. **Delete it.**\n"
        "4. **If you already clicked**, tell IT immediately. The faster "
        "they know, the smaller the damage. Nobody gets in trouble for "
        "honest reporting — they get in trouble for hiding it.\n\n"
        "That's the whole course. The quiz in the next lesson will test "
        "whether you can spot the three flags in real examples."
    )

    lesson_article = Lesson(
        course_id=course.id, order_index=0,
        title="Spotting phishing — the three red flags",
        kind="article",
        body=article_body,
        required=True,
    )
    db.session.add(lesson_article)

    # Quiz lesson
    lesson_quiz = Lesson(
        course_id=course.id, order_index=1,
        title="Quiz — can you spot a phish?",
        kind="quiz",
        body=("Five short scenarios. Pick the strongest red flag in each. "
              "There's no time limit; you can re-take this freely."),
        required=True,
    )
    db.session.add(lesson_quiz)
    db.session.flush()

    questions = [
        {
            "text": ("An email arrives from `it-support@your-org.com` saying "
                     "your password expires in 24 hours and giving you a "
                     "button to renew it. You hover the button and the link "
                     "starts with `https://your-org-it-support.co/sso-renew`. "
                     "What's the strongest red flag?"),
            "kind": "single",
            "explanation": ("The hover target — the actual URL — has a "
                            "different domain (`your-org-it-support.co`) "
                            "from the From-address (`your-org.com`). That "
                            "domain mismatch is the single most reliable "
                            "phishing signal."),
            "options": [
                ("The email mentions a password expiry", False),
                ("*The hover-URL domain doesn't match the sender's domain", True),
                ("The email has a button with the word 'renew' on it", False),
                ("The email arrived during work hours", False),
            ],
        },
        {
            "text": ("A message from someone named like your CEO asks "
                     "you to urgently action a vendor payment to a new "
                     "bank account, ending with: *please keep this between "
                     "us until I'm back from the meeting*. Which red flag "
                     "is the strongest?"),
            "kind": "single",
            "explanation": ("Asking the recipient to bypass normal "
                            "review/approval AND keep it confidential is "
                            "the BEC fingerprint. Real CEOs don't ask "
                            "junior staff to skip controls."),
            "options": [
                ("The email mentions a vendor payment", False),
                ("It's signed by the CEO", False),
                ("*A request to bypass normal approval combined with secrecy", True),
                ("The CEO is in a meeting", False),
            ],
        },
        {
            "text": ("You receive an unexpected email titled *Document "
                     "shared with you* with a button to view a file you "
                     "weren't expecting. Which of these is the SAFE next "
                     "action?"),
            "kind": "single",
            "explanation": ("If you weren't expecting it, don't click. "
                            "Verifying through a separate channel (a "
                            "phone call, a Teams message, walking over) "
                            "is the universal safe move."),
            "options": [
                ("Click the button to see what the document is", False),
                ("Reply asking the sender to confirm", False),
                ("*Verify through a different channel (phone, in-person) before clicking", True),
                ("Forward it to a colleague and ask their opinion", False),
            ],
        },
        {
            "text": ("Which of these are signs that an email might be a "
                     "phishing attempt? (Select all that apply.)"),
            "kind": "multi",
            "explanation": ("Any one of these can be coincidence. Two or "
                            "more in the same email is a strong "
                            "indicator. Hover-URL mismatch is the single "
                            "highest-confidence signal."),
            "options": [
                ("*The hover-URL doesn't match the sender's domain", True),
                ("*The email has unusual urgency about an unusual request", True),
                ("*The sender asks you to bypass normal process", True),
                ("The email has the company logo at the top", False),
                ("*You weren't expecting the message", True),
            ],
        },
        {
            "text": ("You clicked a phishing link before realising it. "
                     "What's the right next step?"),
            "kind": "single",
            "explanation": ("Speed matters more than embarrassment. "
                            "IT can contain the damage if they know "
                            "within minutes. Hiding the click is what "
                            "turns a clickable mistake into a real "
                            "breach."),
            "options": [
                ("Hope nothing happens and don't mention it", False),
                ("Wait to see if anything bad happens before reporting", False),
                ("*Tell IT immediately, even if nothing seems wrong yet", True),
                ("Change your password later when you have time", False),
            ],
        },
    ]
    for i, qd in enumerate(questions):
        q = Question(
            lesson_id=lesson_quiz.id, order_index=i,
            text=qd["text"], kind=qd["kind"],
            explanation=qd["explanation"],
        )
        db.session.add(q)
        db.session.flush()
        for j, (opt_text, is_correct) in enumerate(qd["options"]):
            # Strip leading "*" used for marking correct (kept in dict for clarity)
            txt = opt_text.lstrip("*").strip()
            db.session.add(Option(
                question_id=q.id, order_index=j,
                text=txt, is_correct=is_correct,
            ))


if __name__ == "__main__":
    seed()
