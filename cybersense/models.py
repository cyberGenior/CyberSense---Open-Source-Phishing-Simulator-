"""SQLAlchemy models — Gophish-equivalent data model.

Object map (Gophish -> CyberSense):
    SendingProfile  ->  SendingProfile
    Group           ->  Group + Target (membership)
    Template        ->  EmailTemplate
    LandingPage     ->  LandingPage
    Campaign        ->  Campaign
    Result          ->  Result  (per-target state machine + Event log)

State machine on Result.status:
    sent -> opened -> clicked -> submitted
                                  reported (can happen at any stage)
"""
from __future__ import annotations

from datetime import datetime
import secrets

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Operator accounts. Replaces basic-auth.

    First boot creates a default `admin` user (password = ADMIN_PASSWORD env
    var, or randomly generated and printed to logs once). That user has
    must_change_password=True and is forced to set a new password on first
    login.
    """
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="admin", nullable=False)  # admin | operator | viewer
    must_change_password = db.Column(db.Boolean, default=False, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime)

    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)
        self.must_change_password = False

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)

    @property
    def is_active(self) -> bool:  # Flask-Login hook
        return self.active


RESULT_PENDING = "pending"     # scheduled, not yet sent
RESULT_SENT = "sent"
RESULT_OPENED = "opened"
RESULT_CLICKED = "clicked"
RESULT_SUBMITTED = "submitted"
RESULT_REPORTED = "reported"
RESULT_FAILED = "failed"

RESULT_PROGRESSION = {
    RESULT_PENDING: -1,
    RESULT_FAILED: -1,
    RESULT_SENT: 0,
    RESULT_OPENED: 1,
    RESULT_CLICKED: 2,
    RESULT_SUBMITTED: 3,
}


def _new_rid() -> str:
    """16-byte URL-safe recipient identifier."""
    return secrets.token_urlsafe(12)


class SendingProfile(db.Model):
    __tablename__ = "sending_profiles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    from_address = db.Column(db.String(255), nullable=False)
    smtp_host = db.Column(db.String(255), nullable=False)
    smtp_port = db.Column(db.Integer, nullable=False, default=587)
    smtp_username = db.Column(db.String(255))
    smtp_password = db.Column(db.String(255))
    use_tls = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Group(db.Model):
    __tablename__ = "groups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    targets = db.relationship("Target", backref="group", cascade="all, delete-orphan")


class Target(db.Model):
    __tablename__ = "targets"
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(120))
    last_name = db.Column(db.String(120))
    department = db.Column(db.String(120))
    position = db.Column(db.String(120))
    excluded = db.Column(db.Boolean, default=False)  # opt-out flag (HR)


class EmailTemplate(db.Model):
    __tablename__ = "email_templates"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    html = db.Column(db.Text, nullable=False)
    text = db.Column(db.Text)  # optional plain-text alternative
    description = db.Column(db.String(255))  # what this template is testing
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class LandingPage(db.Model):
    __tablename__ = "landing_pages"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    html = db.Column(db.Text, nullable=False)
    # If true, a POST form submission counts as "submitted credentials" event.
    capture_submit = db.Column(db.Boolean, default=False)
    # Optional URL to redirect to after the learning moment is shown.
    redirect_url = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Campaign(db.Model):
    __tablename__ = "campaigns"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("email_templates.id"), nullable=False)
    landing_id = db.Column(db.Integer, db.ForeignKey("landing_pages.id"), nullable=False)
    sending_profile_id = db.Column(db.Integer, db.ForeignKey("sending_profiles.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False)
    launch_at = db.Column(db.DateTime, default=datetime.utcnow)
    closed_at = db.Column(db.DateTime)
    status = db.Column(db.String(20), default="draft")  # draft|scheduled|running|closed|aborted
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # Window in minutes over which sends are randomised after launch_at.
    # 0 = all at once. Recommended 60–180 for small workspaces so colleagues
    # don't compare notes mid-send.
    send_window_minutes = db.Column(db.Integer, default=0, nullable=False)

    # Pre-launch checklist — the launch endpoint refuses to launch unless
    # prelaunch_completed_at is set. The operator must visit the checklist
    # page, tick every required item, and submit. Audit-logged on completion.
    prelaunch_completed_at = db.Column(db.DateTime)
    prelaunch_by = db.Column(db.String(80))     # operator username
    prelaunch_data = db.Column(db.Text)         # JSON: {item_key: bool, ...}

    template = db.relationship("EmailTemplate")
    landing = db.relationship("LandingPage")
    sending_profile = db.relationship("SendingProfile")
    group = db.relationship("Group")
    results = db.relationship("Result", backref="campaign", cascade="all, delete-orphan")


class Result(db.Model):
    __tablename__ = "results"
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("campaigns.id"), nullable=False, index=True)
    target_id = db.Column(db.Integer, db.ForeignKey("targets.id"), nullable=False)
    rid = db.Column(db.String(32), unique=True, nullable=False, default=_new_rid, index=True)
    status = db.Column(db.String(20), default=RESULT_PENDING)
    scheduled_at = db.Column(db.DateTime, index=True)  # when the mailer should fire
    sent_at = db.Column(db.DateTime)
    opened_at = db.Column(db.DateTime)
    clicked_at = db.Column(db.DateTime)
    submitted_at = db.Column(db.DateTime)
    reported_at = db.Column(db.DateTime)
    last_user_agent = db.Column(db.String(500))
    last_ip = db.Column(db.String(64))

    target = db.relationship("Target")
    events = db.relationship("Event", backref="result", cascade="all, delete-orphan",
                              order_by="Event.at")

    def advance(self, new_status: str) -> bool:
        """Move the state machine forward; ignore regressions."""
        if new_status == RESULT_REPORTED:
            if self.reported_at is None:
                self.reported_at = datetime.utcnow()
            return True
        current = RESULT_PROGRESSION.get(self.status, 0)
        target = RESULT_PROGRESSION.get(new_status, 0)
        if target > current:
            self.status = new_status
            return True
        return False


class Event(db.Model):
    """Append-only event log. One row per signal received."""
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    result_id = db.Column(db.Integer, db.ForeignKey("results.id"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)  # sent|opened|clicked|submitted|reported
    at = db.Column(db.DateTime, default=datetime.utcnow)
    ip = db.Column(db.String(64))
    user_agent = db.Column(db.String(500))
    detail = db.Column(db.Text)  # JSON-ish freeform; NEVER stores credentials


class AuditLog(db.Model):
    """Append-only log of admin actions (for Internal Audit access)."""
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=datetime.utcnow)
    actor = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(120), nullable=False)
    detail = db.Column(db.Text)
