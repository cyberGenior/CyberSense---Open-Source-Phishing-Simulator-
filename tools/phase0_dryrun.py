"""Phase 0 dry-run: create a campaign aimed at the local SMTP catcher and launch it.

Idempotent: re-running creates a new campaign with a fresh timestamp so you can
launch as many dry-runs as you like.
"""
from __future__ import annotations

from datetime import datetime

from cybersense.app import create_app
from cybersense.models import (
    db, SendingProfile, Group, Target, EmailTemplate, LandingPage, Campaign,
)
from cybersense.scheduler import launch_campaign


def get_or_create_group():
    g = Group.query.filter_by(name="Dry-run (Phase 0)").first()
    if g:
        return g
    g = Group(name="Dry-run (Phase 0)")
    db.session.add(g)
    db.session.flush()
    targets = [
        ("aaron.banda@example.com", "Aaron", "Banda", "ICT", "Engineer"),
        ("mwila.phiri@example.com", "Mwila", "Phiri", "Finance", "Accountant"),
        ("chanda.sakala@example.com", "Chanda", "Sakala", "Underwriting", "Underwriter"),
    ]
    for email, first, last, dept, pos in targets:
        db.session.add(Target(group_id=g.id, email=email,
                              first_name=first, last_name=last,
                              department=dept, position=pos))
    db.session.commit()
    return g


def get_local_profile():
    sp = SendingProfile.query.filter_by(name="Local SMTP (dev catch)").first()
    if sp:
        # Make sure it points at the catcher even if someone edited it.
        sp.smtp_host = "127.0.0.1"
        sp.smtp_port = 2525
        sp.use_tls = False
        sp.smtp_username = None
        sp.smtp_password = None
        db.session.commit()
        return sp
    sp = SendingProfile(
        name="Local SMTP (dev catch)",
        from_address="ict-servicedesk@your-org-portal.example.com",
        smtp_host="127.0.0.1", smtp_port=2525, use_tls=False,
    )
    db.session.add(sp)
    db.session.commit()
    return sp


def main():
    app = create_app()
    with app.app_context():
        g = get_or_create_group()
        sp = get_local_profile()
        tmpl = EmailTemplate.query.filter_by(name="01 Password Expiry").first()
        landing = LandingPage.query.filter_by(name="01 Credential — Learning").first()
        if not tmpl or not landing:
            raise SystemExit("Seeded template/landing missing — run seed.py")

        stamp = datetime.utcnow().strftime("%H%M%S")
        c = Campaign(
            name=f"Phase 0 dry-run {stamp}",
            template_id=tmpl.id, landing_id=landing.id,
            sending_profile_id=sp.id, group_id=g.id,
            status="draft",
        )
        db.session.add(c)
        db.session.commit()
        print(f"Created campaign id={c.id}  name={c.name!r}")

        summary = launch_campaign(c.id)
        print()
        print("=== LAUNCH SUMMARY ===")
        print(f"  campaign_id : {summary['campaign_id']}")
        print(f"  total       : {summary['total']}")
        print(f"  sent        : {summary['sent']}")
        print(f"  failed      : {summary['failed']}")
        for rid, reason in summary["failures"]:
            print(f"    fail: result_id={rid}  reason={reason}")


if __name__ == "__main__":
    main()
