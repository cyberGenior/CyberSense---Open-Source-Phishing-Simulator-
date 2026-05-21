"""Public tracking endpoints. These are what the simulated emails point at.

Routes:
    GET  /t/<rid>/open.png  -> 1x1 GIF; records 'opened' event
    GET  /c/<rid>           -> records 'clicked' event; serves the landing page
    POST /c/<rid>           -> records 'submitted' event (boolean only)
    GET  /r/<rid>           -> 'reported' beacon (e.g. one-click report link
                                              the user can be trained to use)

Security posture:
    - No request body content is logged beyond a sanitized event detail.
    - Passwords / OTPs from submitted forms are NEVER read, written or logged.
"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO

from flask import (
    Blueprint, request, abort, render_template_string,
    send_file, current_app, redirect,
)

from ..models import (
    db, Result, Event,
    RESULT_OPENED, RESULT_CLICKED, RESULT_SUBMITTED, RESULT_REPORTED,
)

phish_bp = Blueprint("phish", __name__)


# Single transparent 1x1 GIF.
_PIXEL = bytes.fromhex(
    "47494638396101000100800000ffffff00000021f90401000000002c000000000100010000020144003b"
)


def _get_result_or_404(rid: str) -> Result:
    result = db.session.query(Result).filter_by(rid=rid).first()
    if not result:
        abort(404)
    return result


def _record_event(result: Result, kind: str, detail: str | None = None) -> None:
    ip = request.headers.get("X-Forwarded-For", request.remote_addr) or ""
    ua = request.headers.get("User-Agent", "")[:500]
    result.last_ip = ip[:64]
    result.last_user_agent = ua
    db.session.add(Event(
        result_id=result.id, kind=kind, ip=ip[:64], user_agent=ua,
        detail=detail,
    ))


@phish_bp.get("/t/<rid>/open.png")
def open_pixel(rid: str):
    result = _get_result_or_404(rid)
    if result.opened_at is None:
        result.opened_at = datetime.utcnow()
    result.advance(RESULT_OPENED)
    _record_event(result, "opened")
    db.session.commit()
    return send_file(BytesIO(_PIXEL), mimetype="image/gif")


@phish_bp.get("/c/<rid>")
def click(rid: str):
    result = _get_result_or_404(rid)
    if result.clicked_at is None:
        result.clicked_at = datetime.utcnow()
    result.advance(RESULT_CLICKED)
    _record_event(result, "clicked")
    db.session.commit()

    landing = result.campaign.landing
    # Render landing HTML through Jinja so it can show personalised "Hi <First>".
    ctx = {
        "FirstName": result.target.first_name or "",
        "LastName": result.target.last_name or "",
        "Email": result.target.email,
        "CampaignName": result.campaign.name,
        "RID": result.rid,
        "ReportMailbox": current_app.config["REPORT_MAILBOX"],
    }
    return render_template_string(landing.html, **ctx)


@phish_bp.post("/c/<rid>")
def submit(rid: str):
    """Form-submit handler.

    SECURITY: We DO NOT read or persist any field values. We only record that
    a submission happened. The form data dies with this request.
    """
    result = _get_result_or_404(rid)
    if result.submitted_at is None:
        result.submitted_at = datetime.utcnow()
    result.advance(RESULT_SUBMITTED)
    # Detail: only field NAMES (not values), to help campaign design analytics.
    field_names = sorted(request.form.keys())
    _record_event(result, "submitted", detail=",".join(field_names)[:500])
    db.session.commit()

    landing = result.campaign.landing
    if landing.redirect_url:
        return redirect(landing.redirect_url, code=302)
    # Default: render the same landing page (which should pivot to teaching).
    ctx = {
        "FirstName": result.target.first_name or "",
        "Email": result.target.email,
        "CampaignName": result.campaign.name,
        "Submitted": True,
        "RID": result.rid,
        "ReportMailbox": current_app.config["REPORT_MAILBOX"],
    }
    return render_template_string(landing.html, **ctx)


@phish_bp.get("/r/<rid>")
def reported(rid: str):
    result = _get_result_or_404(rid)
    result.advance(RESULT_REPORTED)
    _record_event(result, "reported")
    db.session.commit()
    return "Thank you — reported.", 200
