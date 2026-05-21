"""Campaign engine.

Responsibilities:
  - Materialize Result rows for each Target in the campaign's Group.
  - For each Result, render the Template with per-recipient context.
  - Rewrite links + inject the tracking pixel.
  - Hand off to mailer.send() and record sent_at / event.

In Windows-local dev, this runs in-process via APScheduler. In production it
should run in a separate worker, but the interface stays the same.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
import logging
import random

from flask import current_app

from .config import Config, is_killswitch_active
from .models import (
    db, Campaign, Result, Target, Event,
    RESULT_PENDING, RESULT_SENT, RESULT_FAILED,
)
from .tracking import (
    render_template_for_target,
    rewrite_links_and_inject_pixel,
    build_click_url,
    build_pixel_url,
)
from .mailer import send as smtp_send, MailerError

log = logging.getLogger("cybersense.scheduler")


def materialize_results(campaign: Campaign,
                         launch_at: datetime,
                         window_minutes: int) -> list[Result]:
    """Create one Result per non-excluded target.

    If window_minutes > 0, randomise the scheduled_at across [launch_at,
    launch_at + window_minutes] so colleagues do not see the same lure at
    the same moment.
    """
    targets: list[Target] = [t for t in campaign.group.targets if not t.excluded]
    results: list[Result] = []
    window_seconds = max(0, window_minutes * 60)
    for t in targets:
        offset = random.randint(0, window_seconds) if window_seconds else 0
        scheduled = launch_at + timedelta(seconds=offset)
        r = Result(
            campaign_id=campaign.id, target_id=t.id,
            status=RESULT_PENDING, scheduled_at=scheduled,
        )
        db.session.add(r)
        results.append(r)
    db.session.commit()
    return results


def _build_context(result: Result, base_url: str) -> dict:
    t = result.target
    domain = current_app.config["CYBERSENSE_DOMAIN"]
    return {
        "FirstName": t.first_name or "",
        "LastName": t.last_name or "",
        "Email": t.email,
        "Position": t.position or "",
        "Department": t.department or "",
        "URL": build_click_url(base_url, result.rid),
        "TrackingURL": build_pixel_url(base_url, result.rid),
        "Domain": domain,
    }


def launch_campaign(campaign_id: int) -> dict:
    """Launch a campaign.

    Behaviour:
      * window=0  → send all results synchronously, return summary.
      * window>0  → schedule results across [launch_at, +window]. Return
                    immediately; the background worker (send_due_results)
                    sends each at its scheduled time.
    """
    campaign: Optional[Campaign] = db.session.get(Campaign, campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")
    if campaign.status not in ("draft", "scheduled"):
        raise ValueError(f"Campaign {campaign_id} is in status {campaign.status!r}")

    if is_killswitch_active():
        raise RuntimeError("Kill-switch active — refusing to launch.")

    # Use campaign.launch_at if it's in the future, otherwise now.
    now = datetime.utcnow()
    launch_at = campaign.launch_at if campaign.launch_at and campaign.launch_at > now else now
    window = campaign.send_window_minutes or 0

    campaign.status = "running"
    campaign.launch_at = launch_at
    db.session.commit()

    results = materialize_results(campaign, launch_at, window)

    if window == 0 and launch_at <= now:
        sent, failed, failures = _process_results(results, campaign)
        return {
            "campaign_id": campaign.id,
            "total": len(results),
            "sent": sent,
            "failed": failed,
            "failures": failures[:10],
            "scheduled": False,
        }

    # Staggered or future launch — background worker handles it.
    return {
        "campaign_id": campaign.id,
        "total": len(results),
        "sent": 0,
        "failed": 0,
        "failures": [],
        "scheduled": True,
        "window_minutes": window,
        "launch_at": launch_at.isoformat(),
    }


def _process_results(results: list[Result], campaign: Campaign) -> tuple[int, int, list]:
    cfg = Config()
    base_url = cfg.phish_base_url
    rewrite_domains = (current_app.config["CYBERSENSE_DOMAIN"], cfg.PHISH_HOST)
    template = campaign.template
    profile = campaign.sending_profile

    sent_count = 0
    failures: list[tuple[int, str]] = []
    for r in results:
        ctx = _build_context(r, base_url)
        try:
            rendered_html = render_template_for_target(template.html, ctx)
            rendered_html = rewrite_links_and_inject_pixel(
                rendered_html, base_url, r.rid, rewrite_domains
            )
            rendered_subject = render_template_for_target(template.subject, ctx)
            rendered_text = (
                render_template_for_target(template.text, ctx) if template.text else None
            )
            smtp_send(
                profile=profile,
                to_address=r.target.email,
                to_name=f"{r.target.first_name or ''} {r.target.last_name or ''}".strip(),
                subject=rendered_subject,
                html_body=rendered_html,
                text_body=rendered_text,
            )
            r.sent_at = datetime.utcnow()
            r.status = RESULT_SENT
            db.session.add(Event(result_id=r.id, kind="sent"))
            sent_count += 1
        except Exception as exc:  # noqa: BLE001 — keep batch resilient
            log.exception("Send failed for result %s", r.rid)
            r.status = RESULT_FAILED
            db.session.add(Event(result_id=r.id, kind="failed", detail=str(exc)[:500]))
            failures.append((r.id, str(exc)))
        db.session.commit()
    return sent_count, len(failures), failures


def send_due_results(app) -> int:
    """Background job — finds pending Results whose scheduled_at has passed
    and sends them. Returns number processed."""
    with app.app_context():
        if is_killswitch_active():
            return 0
        now = datetime.utcnow()
        due = (Result.query
               .filter(Result.status == RESULT_PENDING)
               .filter(Result.scheduled_at <= now)
               .limit(50)
               .all())
        if not due:
            return 0
        # Group by campaign so we reuse render setup per template.
        by_campaign: dict[int, list[Result]] = {}
        for r in due:
            by_campaign.setdefault(r.campaign_id, []).append(r)
        total = 0
        for cid, batch in by_campaign.items():
            c = db.session.get(Campaign, cid)
            if not c:
                continue
            sent, _failed, _ = _process_results(batch, c)
            total += sent
        return total


def close_campaign(campaign_id: int) -> None:
    campaign = db.session.get(Campaign, campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")
    campaign.status = "closed"
    campaign.closed_at = datetime.utcnow()
    db.session.commit()
