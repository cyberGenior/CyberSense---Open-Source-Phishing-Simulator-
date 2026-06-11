"""Public tracking endpoints. These are what the simulated emails point at.

Routes:
    GET  /t/<rid>/open.png  -> 1x1 GIF; records 'opened' event
    GET  /c/<rid>           -> records 'clicked' event; serves the landing page
    POST /c/<rid>           -> records 'submitted' event (boolean only)
    GET  /r/<rid>           -> 'reported' beacon (e.g. one-click report link
                                              the user can be trained to use)

Response-capture window — three regimes per campaign:
    1. Campaign 'running' (or pre-launch 'draft'/'scheduled' with rows that
       have somehow been clicked early) → endpoints accept and record.
    2. Campaign 'closed' AND now is within CAMPAIGN_CLOSE_GRACE_HOURS of
       closed_at → endpoints still accept and record. This is the "late
       clicker" window — recipients who got the lure, didn't engage during
       the launch, but pop back into their inbox hours later.
    3. Campaign 'closed' AND grace window elapsed → endpoints serve a
       friendly "this exercise has ended" page (HTTP 410). No DB writes.

Re-opening a closed campaign clears closed_at so endpoints accept again;
the next close starts a fresh grace window.

Security posture:
    - No request body content is logged beyond a sanitized event detail.
    - Passwords / OTPs from submitted forms are NEVER read, written or logged.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from io import BytesIO

from flask import (
    Blueprint, request, abort, render_template_string,
    send_file, current_app, redirect, make_response,
)

from ..models import (
    db, Result, Campaign, Event,
    RESULT_OPENED, RESULT_CLICKED, RESULT_SUBMITTED, RESULT_REPORTED,
)

phish_bp = Blueprint("phish", __name__)


# Single transparent 1x1 GIF.
_PIXEL = bytes.fromhex(
    "47494638396101000100800000ffffff00000021f90401000000002c000000000100010000020144003b"
)


_CLOSED_PAGE_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Exercise ended</title>
<style>
  body { font-family: Segoe UI, Calibri, Arial, sans-serif; background:#f3f4f6;
         color:#222; margin:0; }
  .wrap { max-width: 520px; margin: 80px auto; background:#fff;
          border:1px solid #e1e5ea; border-radius: 6px; padding: 32px;
          box-shadow:0 1px 3px rgba(0,0,0,.06); text-align:center; }
  h1 { color:#0b3d2e; font-size: 22px; margin: 0 0 10px; }
  p { color:#444; line-height: 1.55; }
  .small { color:#666; font-size: 12px; margin-top: 22px; }
</style></head>
<body>
<div class="wrap">
  <h1>This awareness exercise has ended.</h1>
  <p>The phishing-simulation campaign this link belonged to is closed,
     and the late-response window has elapsed.</p>
  <p>If you have a concern about the original email that brought you
     here, please contact your organisation's ICT team or forward the
     message to your reporting mailbox.</p>
  <p class="small">No information was recorded from this visit.</p>
</div>
</body></html>
"""


def _responses_open(campaign: Campaign) -> tuple[bool, str]:
    """Decide whether this campaign's public endpoints should still record.

    Returns (open, reason). Reason is a debug string for audit / logging,
    not shown to the recipient.
    """
    status = (campaign.status or "").lower()
    if status != "closed":
        # running, draft, scheduled — accept (the recipient has a Result row
        # tied to this campaign, so they were a legitimate target)
        return True, f"status={status}"
    if campaign.closed_at is None:
        # Defensive — closed without a stamp; treat as out-of-window.
        return False, "closed without closed_at"
    grace_hours = current_app.config.get("CAMPAIGN_CLOSE_GRACE_HOURS", 12)
    cutoff = campaign.closed_at + timedelta(hours=grace_hours)
    if datetime.utcnow() <= cutoff:
        return True, f"within grace ({grace_hours}h)"
    return False, f"grace expired (closed_at + {grace_hours}h)"


def _closed_response(content_type: str = "text/html"):
    resp = make_response(_CLOSED_PAGE_HTML, 410)
    resp.headers["Content-Type"] = content_type + "; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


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
    is_open, _ = _responses_open(result.campaign)
    if not is_open:
        # Still serve a pixel so the recipient's mail client doesn't show a
        # broken image, but don't touch the DB.
        return send_file(BytesIO(_PIXEL), mimetype="image/gif")
    if result.opened_at is None:
        result.opened_at = datetime.utcnow()
    result.advance(RESULT_OPENED)
    _record_event(result, "opened")
    db.session.commit()
    return send_file(BytesIO(_PIXEL), mimetype="image/gif")


@phish_bp.get("/c/<rid>")
def click(rid: str):
    result = _get_result_or_404(rid)
    is_open, _ = _responses_open(result.campaign)
    if not is_open:
        return _closed_response()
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
    is_open, _ = _responses_open(result.campaign)
    if not is_open:
        return _closed_response()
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
    is_open, _ = _responses_open(result.campaign)
    if not is_open:
        return _closed_response()
    result.advance(RESULT_REPORTED)
    _record_event(result, "reported")
    db.session.commit()
    return "Thank you — reported.", 200
