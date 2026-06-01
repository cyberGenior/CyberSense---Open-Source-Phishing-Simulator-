"""Learner portal — the LMS half of CyberSense.

Auth model (Phase A): magic-link only.
  - The operator clicks "Send invite" on an Enrolment in the admin UI.
  - The system mints a signed token via itsdangerous.URLSafeTimedSerializer
    using the app SECRET_KEY. The token encodes target_id + a salt.
  - Token is delivered via the link /learn/auth/<token> (currently shown
    in the admin UI for the operator to copy; auto-email is Phase B).
  - When the learner clicks the link, the token is verified, a Flask-Login
    session is established for that Target, and they land in the portal.

The learner can never reach /admin/* — current_user.is_learner gates the
admin routes (and vice versa); see admin.py + the user_loader in app.py.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    current_app, abort, jsonify,
)
from flask_login import login_user, logout_user, login_required, current_user
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from ..models import (
    db, Target, Course, Lesson, Question, Option,
    Enrolment, LessonProgress, QuizAttempt,
    AuditLog,
)


learn_bp = Blueprint("learn", __name__, template_folder="../templates/learn")


# ───────────────────────────── magic-link helpers ─────────────────────────────

MAGIC_LINK_SALT = "learner-magic-link-v1"
MAGIC_LINK_MAX_AGE = 60 * 60 * 24 * 14  # 14 days


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"], salt=MAGIC_LINK_SALT,
    )


def make_magic_token(target_id: int) -> str:
    """Generate a signed token for the given target_id."""
    return _serializer().dumps({"t": target_id})


def make_magic_link(target_id: int) -> str:
    """Generate the full URL a learner clicks to sign in."""
    token = make_magic_token(target_id)
    return url_for("learn.auth", token=token, _external=True)


def _verify_magic_token(token: str) -> Optional[int]:
    try:
        data = _serializer().loads(token, max_age=MAGIC_LINK_MAX_AGE)
    except SignatureExpired:
        return None
    except BadSignature:
        return None
    return data.get("t")


# ───────────────────────────── helpers ─────────────────────────────

def _is_learner() -> bool:
    return (current_user.is_authenticated
            and getattr(current_user, "is_learner", False))


def _learner_required(fn):
    """Like login_required, but rejects operator (User) sessions."""
    from functools import wraps

    @wraps(fn)
    def wrapper(*a, **kw):
        if not _is_learner():
            return redirect(url_for("learn.portal_root"))
        return fn(*a, **kw)
    return wrapper


def _get_or_create_progress(enrolment: Enrolment, lesson: Lesson) -> LessonProgress:
    lp = LessonProgress.query.filter_by(
        enrolment_id=enrolment.id, lesson_id=lesson.id,
    ).first()
    if not lp:
        lp = LessonProgress(
            enrolment_id=enrolment.id, lesson_id=lesson.id,
            started_at=datetime.utcnow(),
        )
        db.session.add(lp)
        db.session.flush()
    elif lp.started_at is None:
        lp.started_at = datetime.utcnow()
    return lp


def _check_course_completion(enrolment: Enrolment) -> None:
    """Set enrolment.completed_at and .score if all required lessons are done."""
    lessons = enrolment.course.lessons
    required = [l for l in lessons if l.required]
    progs = {p.lesson_id: p for p in enrolment.lesson_progresses}
    incomplete = [l for l in required
                  if l.id not in progs or progs[l.id].completed_at is None]
    if incomplete:
        return
    # All required lessons done — compute score (avg of scored lessons)
    scores = [p.score for p in progs.values() if p.score is not None]
    final = round(sum(scores) / len(scores)) if scores else 100
    if enrolment.completed_at is None:
        enrolment.completed_at = datetime.utcnow()
        enrolment.score = final
        enrolment.status = "completed"


# ───────────────────────────── routes ─────────────────────────────

@learn_bp.get("/")
def portal_root():
    """Public landing. If a learner is logged in, send them to their courses."""
    if _is_learner():
        return redirect(url_for("learn.my_courses"))
    return render_template("learn/portal_landing.html")


@learn_bp.get("/auth/<token>")
def auth(token: str):
    """Magic-link landing — validate token, log the learner in."""
    target_id = _verify_magic_token(token)
    if target_id is None:
        flash("Sign-in link is invalid or expired. Ask your training "
              "co-ordinator for a fresh link.", "err")
        return redirect(url_for("learn.portal_root"))
    target = db.session.get(Target, target_id)
    if not target or target.excluded:
        flash("Account is no longer active.", "err")
        return redirect(url_for("learn.portal_root"))
    # If an operator was logged in, log them out first
    if current_user.is_authenticated and not getattr(current_user, "is_learner", False):
        logout_user()
    login_user(target, remember=False)
    db.session.add(AuditLog(
        actor=f"learner:{target.email}",
        action="learner.login",
        detail=f"target_id={target.id}",
    ))
    db.session.commit()
    return redirect(url_for("learn.my_courses"))


@learn_bp.get("/logout")
def logout():
    if _is_learner():
        email = current_user.email
        logout_user()
        db.session.add(AuditLog(
            actor=f"learner:{email}", action="learner.logout", detail=""))
        db.session.commit()
    return redirect(url_for("learn.portal_root"))


@learn_bp.get("/courses")
@_learner_required
def my_courses():
    """List the learner's assigned courses with progress bars."""
    enrolments = (Enrolment.query
                  .filter_by(target_id=current_user.id)
                  .order_by(Enrolment.assigned_at.desc())
                  .all())
    # Compute progress per enrolment
    rows = []
    for e in enrolments:
        total = len([l for l in e.course.lessons if l.required])
        done = sum(1 for p in e.lesson_progresses if p.completed_at)
        pct = round(100 * done / total) if total else 0
        rows.append({"enrolment": e, "total": total, "done": done, "pct": pct})
    return render_template("learn/my_courses.html", rows=rows)


@learn_bp.get("/courses/<int:enrolment_id>")
@_learner_required
def course_view(enrolment_id: int):
    """The course page — list of lessons with their completion state."""
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    if e.target_id != current_user.id:
        abort(403)
    if e.status == "assigned":
        e.status = "in_progress"
        db.session.commit()
    progs = {p.lesson_id: p for p in e.lesson_progresses}
    return render_template("learn/course.html", enrolment=e, progs=progs)


@learn_bp.get("/courses/<int:enrolment_id>/lessons/<int:lesson_id>")
@_learner_required
def lesson_view(enrolment_id: int, lesson_id: int):
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    if e.target_id != current_user.id:
        abort(403)
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != e.course_id:
        abort(404)
    lp = _get_or_create_progress(e, lesson)
    db.session.commit()

    # Render markdown body if present
    body_html = ""
    if lesson.body:
        try:
            import markdown as _md
            body_html = _md.markdown(lesson.body,
                                     extensions=["tables", "fenced_code"])
        except ImportError:
            body_html = lesson.body
    return render_template("learn/lesson.html",
                           enrolment=e, lesson=lesson, lp=lp,
                           body_html=body_html)


@learn_bp.post("/courses/<int:enrolment_id>/lessons/<int:lesson_id>/complete")
@_learner_required
def complete_article(enrolment_id: int, lesson_id: int):
    """Mark an article lesson done — learner clicks 'I've read this'."""
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    if e.target_id != current_user.id:
        abort(403)
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != e.course_id or lesson.kind != "article":
        abort(400)
    lp = _get_or_create_progress(e, lesson)
    if lp.completed_at is None:
        lp.completed_at = datetime.utcnow()
        lp.attempts = (lp.attempts or 0) + 1
    _check_course_completion(e)
    db.session.commit()
    flash("Lesson complete.", "ok")
    return redirect(url_for("learn.course_view", enrolment_id=e.id))


@learn_bp.post("/courses/<int:enrolment_id>/lessons/<int:lesson_id>/quiz")
@_learner_required
def submit_quiz(enrolment_id: int, lesson_id: int):
    """Score a quiz submission. Stores attempt + sets lesson score."""
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    if e.target_id != current_user.id:
        abort(403)
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != e.course_id or lesson.kind not in ("quiz", "exam"):
        abort(400)

    # Score each question
    answers = {}
    correct_count = 0
    total = len(lesson.questions)
    for q in lesson.questions:
        field = f"q{q.id}"
        if q.kind == "multi":
            picked = set(map(int, request.form.getlist(field)))
        elif q.kind == "single":
            v = request.form.get(field)
            picked = {int(v)} if v else set()
        else:  # text — Phase A: skipped from auto-scoring
            picked = set()
        correct = {o.id for o in q.options if o.is_correct}
        if picked and picked == correct:
            correct_count += 1
        answers[str(q.id)] = sorted(picked)

    pct = round(100 * correct_count / total) if total else 0
    passed = pct >= (e.course.pass_threshold if lesson.kind == "exam" else 0)

    lp = _get_or_create_progress(e, lesson)
    attempt = QuizAttempt(
        lesson_progress_id=lp.id,
        started_at=datetime.utcnow(),
        completed_at=datetime.utcnow(),
        score=pct, passed=passed,
        answers_json=json.dumps(answers),
    )
    db.session.add(attempt)
    lp.attempts = (lp.attempts or 0) + 1
    lp.score = max(lp.score or 0, pct)
    # For exam lessons, only mark completed on pass; for quiz, any attempt counts
    if lesson.kind == "quiz":
        lp.completed_at = lp.completed_at or datetime.utcnow()
    elif passed and lp.completed_at is None:
        lp.completed_at = datetime.utcnow()
    _check_course_completion(e)
    db.session.commit()
    return render_template("learn/quiz_result.html",
                           enrolment=e, lesson=lesson, lp=lp,
                           score=pct, total=total, correct=correct_count,
                           passed=passed)


# ───────────────────────────── operator helper ─────────────────────────────
# Exposed so the admin blueprint can render a magic link inline.
# This module-level function is imported by admin.py.

__all__ = ["learn_bp", "make_magic_link", "make_magic_token"]
