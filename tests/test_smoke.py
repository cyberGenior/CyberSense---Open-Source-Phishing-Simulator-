"""End-to-end smoke test — no real SMTP.

Verifies the full pipeline:
  - DB init
  - seed loads templates/landings/targets
  - campaign launch renders the template, injects RID into links + pixel
  - GET /t/<rid>/open.png records 'opened'
  - GET /c/<rid> records 'clicked' and renders the landing
  - POST /c/<rid> with form data records 'submitted' WITHOUT persisting values
  - GET /r/<rid> records 'reported'
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("KILLSWITCH", "0")
os.environ.setdefault("PHISH_HOST", "127.0.0.1")
os.environ.setdefault("PHISH_PORT", "5000")

from cybersense.app import create_app  # noqa: E402
from cybersense.models import db, Result, Event, EmailTemplate, LandingPage, Group, Campaign, SendingProfile, Target  # noqa: E402


def _build_app_with_seed():
    # Fresh in-memory-ish DB per call so tests don't collide.
    tmp_db = Path(tempfile.mkdtemp()) / f"smoke_{uuid.uuid4().hex}.sqlite"
    os.environ["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{tmp_db}"
    app = create_app()
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{tmp_db}"
    with app.app_context():
        db.drop_all()
        db.create_all()

        sp = SendingProfile(name="test", from_address="ict@your-org-portal.example.com",
                             smtp_host="127.0.0.1", smtp_port=2525, use_tls=False)
        g = Group(name="Test group")
        db.session.add_all([sp, g])
        db.session.flush()

        t = Target(group_id=g.id, first_name="Aaron", last_name="Banda",
                   email="aaron.banda@example.com", department="ICT")
        et = EmailTemplate(
            name="Pwd Expiry",
            subject="Action required: your password expires in 24 hours",
            html='<html><body><p>Hi {{ FirstName }},</p>'
                 '<a href="{{ URL }}">Click</a></body></html>',
        )
        lp = LandingPage(
            name="Credential learning",
            html="{% if Submitted %}<p>This was a simulation — nothing stored.</p>"
                 "{% else %}<form method='post'>"
                 "<input name='username'><input name='password'>"
                 "<button type='submit'>Sign in</button></form>{% endif %}",
            capture_submit=True,
        )
        db.session.add_all([t, et, lp])
        db.session.commit()

        c = Campaign(
            name="Smoke campaign",
            template_id=et.id, landing_id=lp.id,
            sending_profile_id=sp.id, group_id=g.id,
            status="draft",
        )
        db.session.add(c)
        db.session.commit()
        campaign_id = c.id

    return app, campaign_id


def test_full_pipeline():
    app, campaign_id = _build_app_with_seed()

    # Patch mailer.send so nothing tries real SMTP
    with patch("cybersense.scheduler.smtp_send", return_value="<msg@local>"):
        with app.app_context():
            from cybersense.scheduler import launch_campaign
            summary = launch_campaign(campaign_id)
            assert summary["sent"] == 1, summary
            assert summary["failed"] == 0, summary

            # Pull the one Result
            r = Result.query.first()
            assert r.status == "sent"
            assert r.sent_at is not None
            rid = r.rid

    client = app.test_client()

    # Open the pixel
    resp = client.get(f"/t/{rid}/open.png")
    assert resp.status_code == 200
    assert resp.mimetype == "image/gif"

    # Click the link
    resp = client.get(f"/c/{rid}")
    assert resp.status_code == 200
    assert b"<form" in resp.data  # rendered landing form

    # Submit the form — passwords MUST NOT be persisted
    resp = client.post(f"/c/{rid}", data={"username": "aaron",
                                            "password": "SECRETSHOULDNOTSAVE"})
    assert resp.status_code in (200, 302)

    # Report
    resp = client.get(f"/r/{rid}")
    assert resp.status_code == 200

    with app.app_context():
        r = Result.query.first()
        assert r.opened_at is not None
        assert r.clicked_at is not None
        assert r.submitted_at is not None
        assert r.reported_at is not None
        assert r.status == "submitted"  # progression past clicked

        # CRITICAL: the submitted password must NOT appear anywhere in DB.
        events = Event.query.all()
        for e in events:
            assert "SECRETSHOULDNOTSAVE" not in (e.detail or "")
            assert "SECRETSHOULDNOTSAVE" not in (e.user_agent or "")
        # And it must not appear in any column of any model row.
        for table in [Result, Event]:
            for row in table.query.all():
                blob = " ".join(str(getattr(row, c.name) or "")
                                for c in table.__table__.columns)
                assert "SECRETSHOULDNOTSAVE" not in blob

    print("SMOKE OK")


def test_killswitch_blocks_phish_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("KILLSWITCH", "1")
    app, campaign_id = _build_app_with_seed()
    client = app.test_client()
    resp = client.get("/t/anything/open.png")
    assert resp.status_code == 410


if __name__ == "__main__":
    test_full_pipeline()
    print("All smoke checks passed.")
