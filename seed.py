"""Seed the dev database with a sending profile, a group, and the three
templates + landing pages from the campaign library.

Usage (after `flask db-init`):
    python seed.py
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
    ("Aaron", "Banda", "aaron.banda@zamre.co.zm", "ICT", "Engineer"),
    ("Mwila", "Phiri", "mwila.phiri@zamre.co.zm", "Finance", "Accountant"),
    ("Chanda", "Sakala", "chanda.sakala@zamre.co.zm", "Underwriting", "Underwriter"),
    ("Tasila", "Mulenga", "tasila.mulenga@zamre.co.zm", "Claims", "Claims Officer"),
    ("Bupe", "Tembo", "bupe.tembo@zamre.co.zm", "HR", "HR Officer"),
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def seed():
    app = create_app()
    with app.app_context():
        if SendingProfile.query.count() == 0:
            db.session.add(SendingProfile(
                name="Local SMTP (dev catch)",
                from_address="ict-servicedesk@zamre-portal.co.zm",
                smtp_host="127.0.0.1",
                smtp_port=2525,
                use_tls=False,
            ))

        if Group.query.count() == 0:
            g = Group(name="All staff (sample)")
            db.session.add(g)
            db.session.flush()
            for first, last, email, dept, pos in SAMPLE_TARGETS:
                db.session.add(Target(
                    group_id=g.id, first_name=first, last_name=last,
                    email=email, department=dept, position=pos,
                ))

        # Email templates
        wanted = [
            ("01 Password Expiry",
             "Action required: your Zambia Re password expires in 24 hours",
             TEMPLATES_DIR / "01_password_expiry.html",
             "Easy · credential phish · baseline · ALL STAFF"),
            ("02 HR Salary Notice",
             "Salary review notice — {{ FirstName }}",
             TEMPLATES_DIR / "02_hr_salary_notice.html",
             "Easy · attachment-style lure · ALL STAFF"),
            ("03 Updated Treaty Slip",
             "Updated 2026 Treaty Slip — please review by EOD",
             TEMPLATES_DIR / "03_treaty_slip.html",
             "Medium · domain-specific lure · UW/Claims"),
            ("04 Accountant Vendor Invoice",
             "Urgent: Outstanding invoice escalation — Lusaka Office Supplies",
             TEMPLATES_DIR / "04_accountant_invoice.html",
             "Medium · vendor invoice + bank-detail change · FINANCE only"),
            ("05 Underwriter Cession Statement",
             "Revised cession statement Q1 2026 — confirm by EOD",
             TEMPLATES_DIR / "05_underwriter_cession.html",
             "Medium · treaty cession + IBAN change · UW/Claims only"),
            ("06 Manager Board Pack",
             "Board pack pre-read — strictly confidential",
             TEMPLATES_DIR / "06_manager_board_pack.html",
             "Medium-Hard · confidentiality lure · HEADS/MGMT only"),
            ("07 MD Salary Review (universal)",
             "2026 Salary Review — confidential",
             TEMPLATES_DIR / "07_md_salary_universal.html",
             "Hard · MD impersonation by display-name · ALL STAFF · requires MD's "
             "written consent per campaign + look-alike domain From-address"),
            ("08 MD Salary Review — follow-up",
             "Re: 2026 Salary Review — still waiting",
             TEMPLATES_DIR / "08_md_salary_followup.html",
             "Hard · pressure follow-up to non-clickers from #07 · only to those "
             "who did not click the original · send 30–60 min after #07"),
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
            ("03 Treaty — Learning",
             LANDINGS_DIR / "03_treaty_learning.html", False),
            ("04 M365 Sign-in — Learning",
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
