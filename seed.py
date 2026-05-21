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
            ("99 SAMPLE — Starter landing",
             LANDINGS_DIR / "99_sample_learning.html", True),
        ]
        for name, path, capture in wanted_landings:
            if LandingPage.query.filter_by(name=name).first():
                continue
            db.session.add(LandingPage(
                name=name, html=_read(path), capture_submit=capture,
            ))

        db.session.commit()
        print("Seeded:",
              SendingProfile.query.count(), "profiles,",
              Group.query.count(), "groups,",
              Target.query.count(), "targets,",
              EmailTemplate.query.count(), "templates,",
              LandingPage.query.count(), "landing pages.")


if __name__ == "__main__":
    seed()
