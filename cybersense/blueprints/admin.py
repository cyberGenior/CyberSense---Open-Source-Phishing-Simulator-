"""Admin web UI — minimal CRUD plus a results dashboard.

Authentication is intentionally simple here (single-admin Basic Auth via env
vars) because this is a Windows-local dev/demo deployment. In production swap
for Flask-Login + the company's SSO/OIDC.
"""
from __future__ import annotations

from functools import wraps
from collections import Counter
from datetime import datetime, timedelta

from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    current_app, Response, abort, g,
)
from flask_login import (
    login_user, logout_user, current_user, login_required,
)

from ..config import is_killswitch_active
from ..models import (
    db, User, SendingProfile, Group, Target, EmailTemplate, LandingPage,
    Campaign, Result, Event, AuditLog,
    Course, Lesson, Question, Option, Enrolment, LessonProgress,
    RESULT_SENT, RESULT_OPENED, RESULT_CLICKED, RESULT_SUBMITTED, RESULT_REPORTED,
    LESSON_KINDS,
)
from ..scheduler import launch_campaign, close_campaign
from .learn import make_magic_link

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin")


def _basic_auth_required(f):
    """Back-compat alias — every admin route uses @login_required now, but
    keeping this name available avoids breaking any forgotten usage."""
    return login_required(f)


def _audit(action: str, detail: str = "") -> None:
    actor = current_user.username if current_user.is_authenticated else "anonymous"
    db.session.add(AuditLog(actor=actor, action=action, detail=detail))
    db.session.commit()


# ---- Auth routes ----
@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter_by(username=username).first()
        if not user or not user.active or not user.check_password(password):
            flash("Invalid username or password.", "err")
            return render_template("admin/login.html", username=username), 401
        login_user(user, remember=False)
        user.last_login_at = datetime.utcnow()
        db.session.commit()
        _audit("user.login", f"username={user.username}")
        # If forced password change, route there first
        if user.must_change_password:
            flash("This is your first sign-in. Please set a new password.", "ok")
            return redirect(url_for("admin.change_password"))
        flash(f"Welcome back, {user.username}.", "ok")
        nxt = request.args.get("next") or url_for("admin.dashboard")
        return redirect(nxt)
    return render_template("admin/login.html", username="")


@admin_bp.get("/logout")
@login_required
def logout():
    uname = current_user.username
    logout_user()
    _audit("user.logout", f"username={uname}")
    flash("Signed out.", "ok")
    return redirect(url_for("admin.login"))


@admin_bp.route("/change_password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_pw = request.form.get("current_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""
        # On forced first change, accept current password OR allow skipping it
        if not current_user.must_change_password:
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "err")
                return render_template("admin/change_password.html"), 401
        elif not current_user.check_password(current_pw):
            flash("Confirm your initial password to set a new one.", "err")
            return render_template("admin/change_password.html"), 401
        if len(new_pw) < 10:
            flash("New password must be at least 10 characters.", "err")
            return render_template("admin/change_password.html"), 400
        if new_pw != confirm_pw:
            flash("New passwords do not match.", "err")
            return render_template("admin/change_password.html"), 400
        if new_pw == current_pw:
            flash("New password must differ from the current one.", "err")
            return render_template("admin/change_password.html"), 400
        current_user.set_password(new_pw)
        db.session.commit()
        _audit("user.password_change", f"username={current_user.username}")
        flash("Password updated.", "ok")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/change_password.html")


# Force the forced-change flow before they can touch anything else
@admin_bp.before_request
def _enforce_password_change():
    if not current_user.is_authenticated:
        return
    if not current_user.must_change_password:
        return
    allowed = {"admin.change_password", "admin.logout", "static"}
    if request.endpoint not in allowed:
        return redirect(url_for("admin.change_password"))


# ═══════════════════════════════════════════════════════════════════════
#  LMS — course / lesson / enrolment management
# ═══════════════════════════════════════════════════════════════════════

def _slugify(s: str) -> str:
    import re
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "course"


@admin_bp.get("/courses")
@login_required
def list_courses():
    courses = Course.query.order_by(Course.created_at.desc()).all()
    rows = []
    for c in courses:
        rows.append({
            "course": c,
            "lesson_count": len(c.lessons),
            "enrol_count": len(c.enrolments),
            "completed_count": sum(1 for e in c.enrolments if e.completed_at),
        })
    return render_template("admin/courses.html", rows=rows)


@admin_bp.route("/courses/new", methods=["GET", "POST"])
@login_required
def new_course():
    if request.method == "POST":
        title = request.form["title"].strip()
        slug = _slugify(request.form.get("slug") or title)
        # Ensure unique slug
        n = 1
        original_slug = slug
        while Course.query.filter_by(slug=slug).first():
            n += 1
            slug = f"{original_slug}-{n}"
        c = Course(
            title=title, slug=slug,
            description=request.form.get("description", "").strip() or None,
            category=request.form.get("category") or "cybersecurity",
            difficulty=request.form.get("difficulty") or "beginner",
            estimated_minutes=int(request.form.get("estimated_minutes") or 10),
            pass_threshold=int(request.form.get("pass_threshold") or 80),
            published=bool(request.form.get("published")),
            created_by=current_user.username,
        )
        db.session.add(c)
        db.session.commit()
        _audit("course.create", f"id={c.id} title={c.title}")
        flash(f"Course '{c.title}' created. Now add lessons.", "ok")
        return redirect(url_for("admin.course_detail", course_id=c.id))
    return render_template("admin/course_form.html", course=None)


@admin_bp.route("/courses/<int:course_id>", methods=["GET"])
@login_required
def course_detail(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    return render_template("admin/course_detail.html", course=c)


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@login_required
def edit_course(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    if request.method == "POST":
        c.title = request.form["title"].strip()
        c.description = request.form.get("description", "").strip() or None
        c.category = request.form.get("category") or "cybersecurity"
        c.difficulty = request.form.get("difficulty") or "beginner"
        c.estimated_minutes = int(request.form.get("estimated_minutes") or 10)
        c.pass_threshold = int(request.form.get("pass_threshold") or 80)
        c.published = bool(request.form.get("published"))
        db.session.commit()
        _audit("course.update", f"id={c.id}")
        flash("Course saved.", "ok")
        return redirect(url_for("admin.course_detail", course_id=c.id))
    return render_template("admin/course_form.html", course=c)


@admin_bp.post("/courses/<int:course_id>/delete")
@login_required
def delete_course(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    if c.enrolments:
        flash(f"Cannot delete — {len(c.enrolments)} enrolment(s) exist. "
              "Withdraw enrolments first.", "err")
        return redirect(url_for("admin.course_detail", course_id=c.id))
    name = c.title
    db.session.delete(c)
    db.session.commit()
    _audit("course.delete", f"id={course_id} title={name}")
    flash(f"Course '{name}' deleted.", "ok")
    return redirect(url_for("admin.list_courses"))


# ── Lessons ──
@admin_bp.route("/courses/<int:course_id>/lessons/new", methods=["GET", "POST"])
@login_required
def new_lesson(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    if request.method == "POST":
        kind = request.form.get("kind", "article")
        if kind not in LESSON_KINDS:
            kind = "article"
        max_idx = max([l.order_index for l in c.lessons], default=-1)
        lesson = Lesson(
            course_id=c.id,
            order_index=max_idx + 1,
            title=request.form["title"].strip(),
            kind=kind,
            body=request.form.get("body", "").strip() or None,
            required=bool(request.form.get("required", "on")),
        )
        db.session.add(lesson)
        db.session.commit()
        _audit("lesson.create", f"course={c.id} lesson={lesson.id} kind={kind}")
        flash(f"Lesson '{lesson.title}' added.", "ok")
        if kind in ("quiz", "exam"):
            return redirect(url_for("admin.edit_lesson",
                                    course_id=c.id, lesson_id=lesson.id))
        return redirect(url_for("admin.course_detail", course_id=c.id))
    return render_template("admin/lesson_form.html", course=c, lesson=None)


@admin_bp.route("/courses/<int:course_id>/lessons/<int:lesson_id>/edit",
                methods=["GET", "POST"])
@login_required
def edit_lesson(course_id: int, lesson_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != c.id:
        abort(404)
    if request.method == "POST":
        lesson.title = request.form["title"].strip()
        lesson.body = request.form.get("body", "").strip() or None
        lesson.required = bool(request.form.get("required"))
        db.session.commit()
        _audit("lesson.update", f"id={lesson.id}")
        flash("Lesson saved.", "ok")
        return redirect(url_for("admin.edit_lesson",
                                course_id=c.id, lesson_id=lesson.id))
    return render_template("admin/lesson_form.html", course=c, lesson=lesson)


@admin_bp.post("/courses/<int:course_id>/lessons/<int:lesson_id>/delete")
@login_required
def delete_lesson(course_id: int, lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != course_id:
        abort(404)
    name = lesson.title
    db.session.delete(lesson)
    db.session.commit()
    _audit("lesson.delete", f"id={lesson_id} title={name}")
    flash(f"Lesson '{name}' deleted.", "ok")
    return redirect(url_for("admin.course_detail", course_id=course_id))


# ── Questions (quiz/exam lessons) ──
@admin_bp.post("/courses/<int:course_id>/lessons/<int:lesson_id>/questions/new")
@login_required
def add_question(course_id: int, lesson_id: int):
    lesson = db.session.get(Lesson, lesson_id) or abort(404)
    if lesson.course_id != course_id:
        abort(404)
    if lesson.kind not in ("quiz", "exam"):
        abort(400, description="Lesson is not a quiz/exam")
    text = request.form["text"].strip()
    kind = request.form.get("kind", "single")
    explanation = request.form.get("explanation", "").strip() or None
    # Options: lines of "*option text" (asterisk = correct) or "option text"
    opt_lines = [ln.strip() for ln in request.form.get("options", "").splitlines()
                  if ln.strip()]
    max_q = max([q.order_index for q in lesson.questions], default=-1)
    q = Question(
        lesson_id=lesson.id, order_index=max_q + 1,
        text=text, kind=kind, explanation=explanation,
    )
    db.session.add(q)
    db.session.flush()
    for i, line in enumerate(opt_lines):
        is_correct = line.startswith("*")
        opt_text = line.lstrip("*").strip()
        db.session.add(Option(
            question_id=q.id, order_index=i,
            text=opt_text, is_correct=is_correct,
        ))
    db.session.commit()
    _audit("question.create", f"lesson={lesson.id} qid={q.id}")
    flash("Question added.", "ok")
    return redirect(url_for("admin.edit_lesson",
                             course_id=course_id, lesson_id=lesson.id))


@admin_bp.post("/courses/<int:course_id>/lessons/<int:lesson_id>/questions/<int:qid>/delete")
@login_required
def delete_question(course_id: int, lesson_id: int, qid: int):
    q = db.session.get(Question, qid) or abort(404)
    if q.lesson_id != lesson_id:
        abort(404)
    db.session.delete(q)
    db.session.commit()
    _audit("question.delete", f"qid={qid}")
    flash("Question deleted.", "ok")
    return redirect(url_for("admin.edit_lesson",
                             course_id=course_id, lesson_id=lesson_id))


# ── Enrolments ──
@admin_bp.get("/courses/<int:course_id>/enrolments")
@login_required
def course_enrolments(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    all_targets = (Target.query
                   .filter_by(excluded=False)
                   .order_by(Target.email)
                   .all())
    enrolled_ids = {e.target_id for e in c.enrolments}
    available = [t for t in all_targets if t.id not in enrolled_ids]
    return render_template(
        "admin/course_enrolments.html",
        course=c, available=available,
    )


@admin_bp.post("/courses/<int:course_id>/enrol")
@login_required
def enrol_target(course_id: int):
    c = db.session.get(Course, course_id) or abort(404)
    target_id = int(request.form["target_id"])
    t = db.session.get(Target, target_id) or abort(404)
    existing = Enrolment.query.filter_by(target_id=t.id, course_id=c.id).first()
    if existing:
        flash(f"{t.email} is already enrolled.", "err")
        return redirect(url_for("admin.course_enrolments", course_id=c.id))
    e = Enrolment(
        target_id=t.id, course_id=c.id,
        assigned_by=current_user.username,
    )
    db.session.add(e)
    db.session.commit()
    _audit("enrolment.create",
           f"course={c.id} target={t.id} ({t.email})")
    flash(f"Enrolled {t.email} in '{c.title}'. "
          "Copy the sign-in link below to send to the learner.", "ok")
    return redirect(url_for("admin.enrolment_detail", enrolment_id=e.id))


@admin_bp.get("/enrolments/<int:enrolment_id>")
@login_required
def enrolment_detail(enrolment_id: int):
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    magic_link = make_magic_link(e.target_id)
    return render_template("admin/enrolment_detail.html",
                            enrolment=e, magic_link=magic_link)


@admin_bp.post("/enrolments/<int:enrolment_id>/withdraw")
@login_required
def withdraw_enrolment(enrolment_id: int):
    e = db.session.get(Enrolment, enrolment_id) or abort(404)
    cid = e.course_id
    db.session.delete(e)
    db.session.commit()
    _audit("enrolment.withdraw", f"enrol={enrolment_id}")
    flash("Enrolment withdrawn.", "ok")
    return redirect(url_for("admin.course_enrolments", course_id=cid))


@admin_bp.get("/docs")
@login_required
def docs_index():
    """List all *.md files in the docs/ folder."""
    from ..config import Config
    import re
    docs_dir = Config.DOCS_DIR
    if not docs_dir.exists():
        return render_template("admin/docs_index.html", docs=[])
    entries = []
    for f in sorted(docs_dir.glob("*.md")):
        # Pull the first H1 from the file (or fall back to the filename)
        title = f.stem.replace("_", " ").replace("-", " ")
        try:
            text = f.read_text(encoding="utf-8", errors="replace")[:2000]
            m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
            if m:
                title = m.group(1).strip()
        except OSError:
            pass
        entries.append({"slug": f.stem, "title": title, "filename": f.name})
    return render_template("admin/docs_index.html", docs=entries)


@admin_bp.get("/docs/<slug>")
@login_required
def docs_view(slug: str):
    """Render one markdown file from docs/ as HTML."""
    from ..config import Config
    import markdown as _md
    docs_dir = Config.DOCS_DIR
    safe = slug.replace("/", "").replace("\\", "").replace("..", "")
    path = docs_dir / f"{safe}.md"
    if not path.exists() or not path.is_file():
        abort(404)
    raw = path.read_text(encoding="utf-8", errors="replace")
    html = _md.markdown(raw, extensions=["tables", "fenced_code", "toc"])
    return render_template("admin/docs_view.html", slug=safe,
                           filename=path.name, content=html)


def _risk_band(score: int) -> str:
    """Categorise a composite risk score for badge colouring."""
    if score >= 6:
        return "high"
    if score >= 3:
        return "medium"
    if score >= 1:
        return "low"
    return "none"


@admin_bp.get("/people")
@_basic_auth_required
def people_view():
    """Per-person cumulative behaviour across ALL campaigns.

    Aggregates by recipient email (people often appear in multiple groups
    over time). Counts opens/clicks/submits/reports across the full history
    and produces a composite risk score.

    Visibility note: per-individual data is here for ICT coaching purposes.
    Reports going to Exec Management must use the department aggregate
    (/people/by_department) — never this page directly.
    """
    # Build aggregates keyed by email address.
    people: dict[str, dict] = {}
    rows = (db.session.query(Result, Target)
              .join(Target, Result.target_id == Target.id)
              .all())
    for r, t in rows:
        key = (t.email or "").lower()
        if not key:
            continue
        p = people.setdefault(key, {
            "email": t.email,
            "first_name": t.first_name or "",
            "last_name": t.last_name or "",
            "department": t.department or "—",
            "position": t.position or "",
            "excluded": t.excluded,
            "campaigns": 0,
            "opened": 0,
            "clicked": 0,
            "submitted": 0,
            "reported": 0,
            "last_activity": None,
        })
        p["campaigns"] += 1
        if r.opened_at:
            p["opened"] += 1
        if r.clicked_at:
            p["clicked"] += 1
        if r.submitted_at:
            p["submitted"] += 1
        if r.reported_at:
            p["reported"] += 1
        latest = max(filter(None, [r.opened_at, r.clicked_at, r.submitted_at,
                                    r.reported_at, r.sent_at]), default=None)
        if latest and (not p["last_activity"] or latest > p["last_activity"]):
            p["last_activity"] = latest

    # Compute risk scores and sort
    for p in people.values():
        p["score"] = (p["submitted"] * 3) + (p["clicked"] * 2) + p["opened"] - (p["reported"] * 2)
        p["band"] = _risk_band(p["score"])

    people_list = sorted(people.values(), key=lambda x: (-x["score"], x["email"]))

    # Department-level aggregates (the report management actually gets)
    dept_agg: dict[str, dict] = {}
    for p in people.values():
        d = dept_agg.setdefault(p["department"], {
            "department": p["department"],
            "people": 0, "campaigns": 0,
            "opened": 0, "clicked": 0, "submitted": 0, "reported": 0,
        })
        d["people"] += 1
        for k in ("campaigns", "opened", "clicked", "submitted", "reported"):
            d[k] += p[k]
    for d in dept_agg.values():
        # Rates as percentages of campaigns the department participated in
        c = d["campaigns"] or 1
        d["click_rate_pct"] = round(100 * d["clicked"] / c)
        d["submit_rate_pct"] = round(100 * d["submitted"] / c)
        d["report_rate_pct"] = round(100 * d["reported"] / c)

    dept_list = sorted(dept_agg.values(), key=lambda x: -x["click_rate_pct"])

    return render_template(
        "admin/people.html",
        people=people_list,
        depts=dept_list,
        total_people=len(people_list),
        repeat_clickers=sum(1 for p in people_list if p["clicked"] >= 2),
    )


@admin_bp.get("/")
@_basic_auth_required
def dashboard():
    campaigns = Campaign.query.order_by(Campaign.created_at.desc()).all()
    stats = {
        "groups": Group.query.count(),
        "targets": Target.query.count(),
        "templates": EmailTemplate.query.count(),
        "landing_pages": LandingPage.query.count(),
        "campaigns": len(campaigns),
        "killswitch": is_killswitch_active(),
    }
    return render_template("admin/dashboard.html", campaigns=campaigns, stats=stats)


# ---- Campaigns ----
@admin_bp.get("/campaigns/new")
@_basic_auth_required
def new_campaign_form():
    preselect = {
        "group_id": request.args.get("group_id", type=int),
        "landing_id": request.args.get("landing_id", type=int),
        "sending_profile_id": request.args.get("sending_profile_id", type=int),
        "template_id": request.args.get("template_id", type=int),
        "name_prefix": request.args.get("name_prefix", default=""),
    }
    return render_template(
        "admin/campaign_form.html",
        templates=EmailTemplate.query.order_by(EmailTemplate.name).all(),
        landings=LandingPage.query.order_by(LandingPage.name).all(),
        groups=Group.query.order_by(Group.name).all(),
        profiles=SendingProfile.query.order_by(SendingProfile.name).all(),
        preselect=preselect,
    )


@admin_bp.post("/campaigns/new")
@_basic_auth_required
def create_campaign():
    from datetime import datetime as _dt
    launch_at_str = (request.form.get("launch_at") or "").strip()
    launch_at = None
    if launch_at_str:
        try:
            launch_at = _dt.fromisoformat(launch_at_str)
        except ValueError:
            flash("Invalid launch date — using current time.", "err")
    c = Campaign(
        name=request.form["name"],
        template_id=int(request.form["template_id"]),
        landing_id=int(request.form["landing_id"]),
        sending_profile_id=int(request.form["sending_profile_id"]),
        group_id=int(request.form["group_id"]),
        send_window_minutes=int(request.form.get("send_window_minutes") or 0),
        launch_at=launch_at or _dt.utcnow(),
        status="draft",
    )
    db.session.add(c)
    db.session.commit()
    _audit("campaign.create",
           f"id={c.id} name={c.name} window={c.send_window_minutes}min")
    flash(f"Campaign '{c.name}' created. Review then launch.", "ok")
    return redirect(url_for("admin.campaign_detail", campaign_id=c.id))


@admin_bp.get("/campaigns/<int:campaign_id>/edit")
@_basic_auth_required
def edit_campaign_form(campaign_id: int):
    c = db.session.get(Campaign, campaign_id) or abort(404)
    if c.status != "draft":
        flash("Only draft campaigns can be edited. Once launched, a campaign "
              "is immutable so per-recipient tracking stays consistent.", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))
    return render_template(
        "admin/campaign_form.html",
        campaign=c,
        templates=EmailTemplate.query.order_by(EmailTemplate.name).all(),
        landings=LandingPage.query.order_by(LandingPage.name).all(),
        groups=Group.query.order_by(Group.name).all(),
        profiles=SendingProfile.query.order_by(SendingProfile.name).all(),
        preselect=None,
    )


@admin_bp.post("/campaigns/<int:campaign_id>/edit")
@_basic_auth_required
def update_campaign(campaign_id: int):
    from datetime import datetime as _dt
    c = db.session.get(Campaign, campaign_id) or abort(404)
    if c.status != "draft":
        flash("Cannot edit a launched campaign.", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))

    launch_at_str = (request.form.get("launch_at") or "").strip()
    launch_at = None
    if launch_at_str:
        try:
            launch_at = _dt.fromisoformat(launch_at_str)
        except ValueError:
            flash("Invalid launch date — using current time.", "err")

    c.name = request.form["name"]
    c.template_id = int(request.form["template_id"])
    c.landing_id = int(request.form["landing_id"])
    c.sending_profile_id = int(request.form["sending_profile_id"])
    c.group_id = int(request.form["group_id"])
    c.send_window_minutes = int(request.form.get("send_window_minutes") or 0)
    c.launch_at = launch_at or _dt.utcnow()

    # Editing the configuration invalidates the prior checklist confirmation —
    # the operator confirmed seven items for the OLD config, not this one.
    had_prelaunch = c.prelaunch_completed_at is not None
    c.prelaunch_completed_at = None
    c.prelaunch_by = None
    c.prelaunch_data = None

    db.session.commit()
    _audit("campaign.edit",
           f"id={c.id} name={c.name} window={c.send_window_minutes}min "
           f"prelaunch_reset={had_prelaunch}")
    if had_prelaunch:
        flash(f"Campaign '{c.name}' updated. Pre-launch checklist was reset — "
              "re-tick the seven items before launching.", "ok")
    else:
        flash(f"Campaign '{c.name}' updated.", "ok")
    return redirect(url_for("admin.campaign_detail", campaign_id=c.id))


@admin_bp.get("/campaigns/<int:campaign_id>")
@_basic_auth_required
def campaign_detail(campaign_id: int):
    c = db.session.get(Campaign, campaign_id) or abort(404)
    results = Result.query.filter_by(campaign_id=c.id).all()
    counts = Counter()
    submitted = 0
    reported = 0
    orphans = 0
    by_dept: Counter = Counter()
    for r in results:
        counts[r.status] += 1
        if r.submitted_at:
            submitted += 1
        if r.reported_at:
            reported += 1
        if r.target is None:
            orphans += 1
            by_dept["(target removed)"] += 1
        else:
            by_dept[r.target.department or "Unknown"] += 1
    non_clicker_count = len(_non_clicker_target_ids(c))
    grace_hours = current_app.config.get("CAMPAIGN_CLOSE_GRACE_HOURS", 12)
    grace_cutoff = None
    grace_remaining_seconds = None
    grace_expired = False
    if c.closed_at:
        grace_cutoff = c.closed_at + timedelta(hours=grace_hours)
        delta = (grace_cutoff - datetime.utcnow()).total_seconds()
        if delta > 0:
            grace_remaining_seconds = int(delta)
        else:
            grace_expired = True
    # Current public URL — recomputed on every render via auto-discovery
    from ..config import Config as _Config
    current_public_url = _Config().phish_base_url
    return render_template(
        "admin/campaign_detail.html",
        campaign=c, results=results,
        counts=counts, submitted=submitted, reported=reported,
        total=len(results), orphans=orphans, by_dept=by_dept,
        non_clicker_count=non_clicker_count,
        grace_hours=grace_hours,
        grace_cutoff=grace_cutoff,
        grace_remaining_seconds=grace_remaining_seconds,
        grace_expired=grace_expired,
        current_public_url=current_public_url,
    )


# Pre-launch checklist items the operator must tick before Launch is allowed.
PRELAUNCH_ITEMS = [
    ("auth_memo",      "Authorisation memo for this specific campaign signed by Head of ICT"),
    ("opt_out",        "HR has confirmed the current opt-out list and excluded targets are marked"),
    ("soc_notified",   "SOC / on-call ICT contact has been notified that simulated phish is going out"),
    ("killswitch",     "Kill-switch is reachable (you know the docker compose exec command)"),
    ("preview",        "I have previewed the email template AND the landing page (both states)"),
    ("test_send",      "I have sent a test email to my own mailbox in the last 24 hours"),
    ("md_consent",     "If the lure impersonates a named executive: that person has written consent for THIS campaign"),
]


@admin_bp.route("/campaigns/<int:campaign_id>/prelaunch", methods=["GET", "POST"])
@_basic_auth_required
def prelaunch_checklist(campaign_id: int):
    """Operator must complete this checklist before the Launch button activates.

    Stored as JSON on Campaign.prelaunch_data; completion stamps
    prelaunch_completed_at + prelaunch_by. Every check is audit-logged.
    """
    import json as _json
    c = db.session.get(Campaign, campaign_id) or abort(404)
    if request.method == "POST":
        checked = {key: (request.form.get(key) == "on") for key, _ in PRELAUNCH_ITEMS}
        missing = [label for key, label in PRELAUNCH_ITEMS if not checked[key]]
        if missing:
            flash(f"Pre-launch incomplete: {len(missing)} item(s) not ticked. "
                  "The Launch button stays disabled until every item is confirmed.", "err")
            return render_template("admin/campaign_prelaunch.html",
                                   campaign=c, items=PRELAUNCH_ITEMS, checked=checked), 400
        c.prelaunch_data = _json.dumps(checked)
        c.prelaunch_completed_at = datetime.utcnow()
        c.prelaunch_by = current_user.username
        db.session.commit()
        _audit("campaign.prelaunch_complete",
               f"id={c.id} all 7 items ticked by {current_user.username}")
        flash("Pre-launch checklist complete. The Launch button is now active.", "ok")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))
    # GET: render the form
    existing = {}
    if c.prelaunch_data:
        try:
            existing = _json.loads(c.prelaunch_data)
        except _json.JSONDecodeError:
            existing = {}
    return render_template("admin/campaign_prelaunch.html",
                           campaign=c, items=PRELAUNCH_ITEMS, checked=existing)


@admin_bp.post("/campaigns/<int:campaign_id>/launch")
@_basic_auth_required
def launch(campaign_id: int):
    c = db.session.get(Campaign, campaign_id) or abort(404)
    if not c.prelaunch_completed_at:
        flash("Launch blocked — complete the pre-launch checklist first. "
              "The checklist is the operator's written confirmation that "
              "this campaign meets the programme's governance requirements.", "err")
        return redirect(url_for("admin.prelaunch_checklist", campaign_id=c.id))
    try:
        summary = launch_campaign(campaign_id)
    except Exception as exc:  # noqa: BLE001 — show error to operator
        flash(f"Launch failed: {exc}", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=campaign_id))
    _audit("campaign.launch",
           f"id={campaign_id} sent={summary['sent']} failed={summary['failed']}")
    category = "ok" if summary["failed"] == 0 else "err"
    msg = f"Launched: {summary['sent']} sent, {summary['failed']} failed."
    if summary["failures"]:
        first_reason = summary["failures"][0][1]
        msg += f" First failure: {first_reason}"
    flash(msg, category)
    return redirect(url_for("admin.campaign_detail", campaign_id=campaign_id))


@admin_bp.post("/campaigns/<int:campaign_id>/close")
@_basic_auth_required
def close(campaign_id: int):
    close_campaign(campaign_id)
    grace = current_app.config.get("CAMPAIGN_CLOSE_GRACE_HOURS", 12)
    _audit("campaign.close", f"id={campaign_id} grace_hours={grace}")
    flash(f"Campaign closed. Late responses will continue to register for "
          f"{grace} hour(s), then the link returns an 'exercise ended' page.",
          "ok")
    return redirect(url_for("admin.campaign_detail", campaign_id=campaign_id))


@admin_bp.post("/campaigns/<int:campaign_id>/resend-non-clickers")
@_basic_auth_required
def resend_non_clickers(campaign_id: int):
    """Re-send the lure to anyone who hasn't clicked yet, using the CURRENT
    tunnel URL. Designed for the case where cloudflared rotated since launch
    and the URLs baked into the original emails are now dead.

    Auto-reopens the campaign if it's in 'closed' state — there's no point
    sending fresh links to a campaign that would reject the resulting clicks
    with a 410 'exercise ended' page.
    """
    from ..scheduler import _process_results
    from ..models import RESULT_PROGRESSION, RESULT_CLICKED
    from ..config import Config

    c = db.session.get(Campaign, campaign_id) or abort(404)
    if c.status not in ("running", "closed"):
        flash(f"Cannot resend &mdash; campaign is '{c.status}'. "
              "Only running or closed campaigns can be re-sent.", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))

    # Pick rows that haven't reached 'clicked' (progression value < 'clicked')
    threshold = RESULT_PROGRESSION[RESULT_CLICKED]
    all_results = Result.query.filter_by(campaign_id=c.id).all()
    targets = [
        r for r in all_results
        if RESULT_PROGRESSION.get(r.status, -1) < threshold
        and r.target is not None  # skip orphans
    ]
    if not targets:
        flash("Nothing to resend &mdash; every recipient has already clicked, "
              "submitted, or moved past the click stage.", "ok")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))

    # Auto-reopen if needed so the fresh-URL clicks aren't blocked
    auto_reopened = False
    previous_closed_at = c.closed_at
    if c.status == "closed":
        c.status = "running"
        c.closed_at = None
        db.session.commit()
        auto_reopened = True
        _audit("campaign.auto_reopen",
               f"id={c.id} previous_closed_at={previous_closed_at} reason=resend")

    current_url = Config().phish_base_url
    sent, failed, failures = _process_results(targets, c)

    _audit("campaign.resend_non_clickers",
           f"id={c.id} resent={sent} failed={failed} url={current_url} "
           f"auto_reopened={auto_reopened}")

    bits = [f"Resent {sent} email(s) using {current_url}."]
    if auto_reopened:
        bits.append("Campaign auto-reopened so fresh-URL clicks register.")
    if failed:
        first = failures[0][1] if failures else "unknown"
        bits.append(f"{failed} failure(s); first: {first}")
    flash(" ".join(bits), "ok" if failed == 0 else "err")
    return redirect(url_for("admin.campaign_detail", campaign_id=c.id))


@admin_bp.post("/campaigns/<int:campaign_id>/reopen")
@_basic_auth_required
def reopen(campaign_id: int):
    """Reopen a closed campaign.

    Flips status back to 'running' and clears closed_at, so the phish
    endpoints accept responses again. Useful when the grace window
    elapsed but a late clicker just arrived, or when the operator wants
    a multi-day exercise to remain open across an explicit pause.
    """
    c = db.session.get(Campaign, campaign_id) or abort(404)
    if c.status != "closed":
        flash(f"Cannot reopen — campaign is '{c.status}', not closed.", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))
    previous_closed_at = c.closed_at
    c.status = "running"
    c.closed_at = None
    db.session.commit()
    _audit("campaign.reopen",
           f"id={c.id} previous_closed_at={previous_closed_at}")
    flash("Campaign reopened — responses will register normally again. "
          "Re-closing will start a fresh grace window.", "ok")
    return redirect(url_for("admin.campaign_detail", campaign_id=c.id))


def _campaign_metrics(c: Campaign) -> dict:
    """Compute headline metrics for one campaign."""
    results = Result.query.filter_by(campaign_id=c.id).all()
    total = len(results)
    delivered = sum(1 for r in results if r.sent_at)
    opened = sum(1 for r in results if r.opened_at)
    clicked = sum(1 for r in results if r.clicked_at)
    submitted = sum(1 for r in results if r.submitted_at)
    reported = sum(1 for r in results if r.reported_at)
    pending = sum(1 for r in results if r.status == "pending")
    failed = sum(1 for r in results if r.status == "failed")

    def pct(n, d):
        return round(100 * n / d, 1) if d else 0.0

    open_rate = pct(opened, delivered)
    click_rate = pct(clicked, delivered)
    submit_rate = pct(submitted, delivered)
    report_rate = pct(reported, delivered)

    first_click = min((r.clicked_at for r in results if r.clicked_at), default=None)
    first_report = min((r.reported_at for r in results if r.reported_at), default=None)
    first_submit = min((r.submitted_at for r in results if r.submitted_at), default=None)

    def td_str(start, end):
        if not start or not end:
            return None
        delta = end - start
        secs = int(delta.total_seconds())
        if secs < 60:
            return f"{secs} sec"
        if secs < 3600:
            return f"{secs // 60} min {secs % 60} sec"
        return f"{secs // 3600} h {(secs % 3600) // 60} min"

    launch_at = c.launch_at
    return {
        "total": total, "delivered": delivered,
        "opened": opened, "clicked": clicked,
        "submitted": submitted, "reported": reported,
        "pending": pending, "failed": failed,
        "open_rate": open_rate, "click_rate": click_rate,
        "submit_rate": submit_rate, "report_rate": report_rate,
        "first_click_at": first_click,
        "first_report_at": first_report,
        "first_submit_at": first_submit,
        "time_to_first_click": td_str(launch_at, first_click),
        "time_to_first_report": td_str(launch_at, first_report),
        "time_to_first_submit": td_str(launch_at, first_submit),
    }


@admin_bp.get("/campaigns/<int:campaign_id>/report")
@_basic_auth_required
def campaign_report(campaign_id: int):
    """Printable single-page report with all metrics + dates.
    Aggregate-style; safe to show to management."""
    c = db.session.get(Campaign, campaign_id) or abort(404)
    metrics = _campaign_metrics(c)
    # Department breakdown for this campaign
    by_dept: dict[str, dict] = {}
    for r in c.results:
        dname = (r.target.department if r.target else "(target removed)") or "Unknown"
        d = by_dept.setdefault(dname, {
            "department": dname, "total": 0,
            "opened": 0, "clicked": 0, "submitted": 0, "reported": 0,
        })
        d["total"] += 1
        if r.opened_at: d["opened"] += 1
        if r.clicked_at: d["clicked"] += 1
        if r.submitted_at: d["submitted"] += 1
        if r.reported_at: d["reported"] += 1
    for d in by_dept.values():
        t = d["total"] or 1
        d["click_pct"] = round(100 * d["clicked"] / t, 1)
        d["submit_pct"] = round(100 * d["submitted"] / t, 1)
        d["report_pct"] = round(100 * d["reported"] / t, 1)
    return render_template(
        "admin/campaign_report.html",
        campaign=c, metrics=metrics,
        depts=sorted(by_dept.values(), key=lambda x: -x["click_pct"]),
        generated_at=datetime.utcnow(),
    )


@admin_bp.get("/campaigns/<int:campaign_id>/report.pdf")
@_basic_auth_required
def campaign_report_pdf(campaign_id: int):
    """Render the campaign report as a paginated, well-formatted PDF.
    Suitable for the quarterly executive pack or for Internal Audit."""
    c = db.session.get(Campaign, campaign_id) or abort(404)
    metrics = _campaign_metrics(c)
    # Same dept breakdown logic as the HTML report
    by_dept: dict[str, dict] = {}
    for r in c.results:
        dname = (r.target.department if r.target else "(target removed)") or "Unknown"
        d = by_dept.setdefault(dname, {
            "department": dname, "total": 0,
            "opened": 0, "clicked": 0, "submitted": 0, "reported": 0,
        })
        d["total"] += 1
        if r.opened_at: d["opened"] += 1
        if r.clicked_at: d["clicked"] += 1
        if r.submitted_at: d["submitted"] += 1
        if r.reported_at: d["reported"] += 1
    for d in by_dept.values():
        t = d["total"] or 1
        d["click_pct"] = round(100 * d["clicked"] / t, 1)
        d["submit_pct"] = round(100 * d["submitted"] / t, 1)
        d["report_pct"] = round(100 * d["reported"] / t, 1)
    html = render_template(
        "admin/campaign_report_pdf.html",
        campaign=c, metrics=metrics,
        depts=sorted(by_dept.values(), key=lambda x: -x["click_pct"]),
        results=sorted(c.results,
                       key=lambda r: (r.target.department or "" if r.target else "z",
                                       r.target.email if r.target else "")),
        generated_at=datetime.utcnow(),
    )
    # Render PDF
    try:
        from weasyprint import HTML
    except ImportError:
        abort(501, description="PDF generation requires weasyprint to be installed.")
    pdf_bytes = HTML(string=html, base_url=request.url_root).write_pdf()
    _audit("campaign.export_pdf", f"id={c.id} bytes={len(pdf_bytes)}")
    safe_name = c.name.replace(" ", "_").replace("/", "-")[:80]
    fname = f"{safe_name}-report.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@admin_bp.get("/campaigns/<int:campaign_id>/export.csv")
@_basic_auth_required
def campaign_export_csv(campaign_id: int):
    """Full per-recipient row dump for Internal Audit / external auditor."""
    import csv, io
    c = db.session.get(Campaign, campaign_id) or abort(404)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "campaign_id", "campaign_name",
        "rid", "email", "first_name", "last_name", "department", "position",
        "status", "scheduled_at_utc", "sent_at_utc", "opened_at_utc",
        "clicked_at_utc", "submitted_at_utc", "reported_at_utc",
        "last_ip", "last_user_agent",
    ])
    def iso(dt):
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else ""
    for r in c.results:
        t = r.target
        w.writerow([
            c.id, c.name, r.rid,
            t.email if t else "",
            t.first_name if t else "",
            t.last_name if t else "",
            t.department if t else "",
            t.position if t else "",
            r.status,
            iso(r.scheduled_at), iso(r.sent_at), iso(r.opened_at),
            iso(r.clicked_at), iso(r.submitted_at), iso(r.reported_at),
            r.last_ip or "", r.last_user_agent or "",
        ])
    _audit("campaign.export_csv", f"id={c.id} rows={len(c.results)}")
    fname = f"campaign-{c.id}-{c.name.replace(' ', '_')}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


def _non_clicker_target_ids(campaign: Campaign) -> list[int]:
    """Target IDs from this campaign who got the mail (sent or opened) but
    did NOT click, did NOT submit, and did NOT report.

    Excludes:
      - status 'pending' (no opportunity yet)
      - status 'failed' (no opportunity)
      - anyone with clicked_at / submitted_at / reported_at set
      - orphan results whose target was deleted
    """
    rows = (Result.query
            .filter_by(campaign_id=campaign.id)
            .filter(Result.status.in_([RESULT_SENT, RESULT_OPENED]))
            .filter(Result.clicked_at.is_(None))
            .filter(Result.submitted_at.is_(None))
            .filter(Result.reported_at.is_(None))
            .all())
    return [r.target_id for r in rows
            if r.target is not None and not r.target.excluded]


@admin_bp.get("/campaigns/<int:campaign_id>/followup_count")
@_basic_auth_required
def followup_count(campaign_id: int):
    """Lightweight JSON endpoint — used by the detail page to show how many
    non-clickers a follow-up would target. (Not currently called by JS;
    available for future enhancement.)"""
    c = db.session.get(Campaign, campaign_id) or abort(404)
    from flask import jsonify
    return jsonify({"non_clickers": len(_non_clicker_target_ids(c))})


@admin_bp.post("/campaigns/<int:campaign_id>/followup")
@_basic_auth_required
def create_followup(campaign_id: int):
    """Create a new Group containing this campaign's non-clickers, then
    redirect to the new-campaign form with same landing + sender pre-filled."""
    c = db.session.get(Campaign, campaign_id) or abort(404)
    target_ids = _non_clicker_target_ids(c)
    if not target_ids:
        flash("No non-clickers found — every recipient who got the mail "
              "either clicked, submitted, reported, or is still pending.", "err")
        return redirect(url_for("admin.campaign_detail", campaign_id=c.id))

    base_name = f"Follow-up: {c.name}"
    name = base_name
    n = 2
    while Group.query.filter_by(name=name).first():
        name = f"{base_name} ({n})"
        n += 1

    g = Group(name=name)
    db.session.add(g)
    db.session.flush()
    # Re-create Target rows in the new group (one per source target).
    # We copy the personal data rather than referencing the same row so the
    # new group can be edited independently (e.g. excluded list per campaign).
    src_targets = {t.id: t for t in Target.query.filter(Target.id.in_(target_ids)).all()}
    for tid in target_ids:
        src = src_targets.get(tid)
        if not src:
            continue
        db.session.add(Target(
            group_id=g.id, email=src.email,
            first_name=src.first_name, last_name=src.last_name,
            department=src.department, position=src.position,
        ))
    db.session.commit()
    _audit("campaign.followup_group",
           f"from_campaign={c.id} new_group={g.id} non_clickers={len(target_ids)}")
    flash(f"Created group '{g.name}' with {len(target_ids)} non-clickers. "
          f"Pick a follow-up template (#08 recommended) and launch.", "ok")
    return redirect(url_for(
        "admin.new_campaign_form",
        group_id=g.id,
        landing_id=c.landing_id,
        sending_profile_id=c.sending_profile_id,
        name_prefix=f"Follow-up: {c.name}",
    ))


@admin_bp.post("/campaigns/<int:campaign_id>/delete")
@_basic_auth_required
def delete_campaign(campaign_id: int):
    c = db.session.get(Campaign, campaign_id) or abort(404)
    name = c.name
    # Cascade rules on Campaign.results delete Result + Event rows; safe to drop.
    db.session.delete(c)
    db.session.commit()
    _audit("campaign.delete", f"id={campaign_id} name={name}")
    flash(f"Campaign '{name}' deleted (along with its results).", "ok")
    return redirect(url_for("admin.dashboard"))


# ---- Sending profiles ----
@admin_bp.get("/sending_profiles")
@_basic_auth_required
def list_sending_profiles():
    profiles = SendingProfile.query.order_by(SendingProfile.name).all()
    return render_template("admin/sending_profiles.html", profiles=profiles)


@admin_bp.route("/sending_profiles/new", methods=["GET", "POST"])
@_basic_auth_required
def new_sending_profile():
    if request.method == "POST":
        sp = SendingProfile(
            name=request.form["name"].strip(),
            from_address=request.form["from_address"].strip(),
            smtp_host=request.form["smtp_host"].strip(),
            smtp_port=int(request.form["smtp_port"]),
            smtp_username=request.form.get("smtp_username", "").strip() or None,
            smtp_password=request.form.get("smtp_password") or None,
            use_tls=bool(request.form.get("use_tls")),
        )
        db.session.add(sp)
        db.session.commit()
        _audit("sending_profile.create", f"id={sp.id} name={sp.name}")
        flash(f"Sending profile '{sp.name}' created.", "ok")
        return redirect(url_for("admin.list_sending_profiles"))
    return render_template("admin/sending_profile_form.html", sp=None)


@admin_bp.route("/sending_profiles/<int:sp_id>/edit", methods=["GET", "POST"])
@_basic_auth_required
def edit_sending_profile(sp_id: int):
    sp = db.session.get(SendingProfile, sp_id) or abort(404)
    if request.method == "POST":
        sp.name = request.form["name"].strip()
        sp.from_address = request.form["from_address"].strip()
        sp.smtp_host = request.form["smtp_host"].strip()
        sp.smtp_port = int(request.form["smtp_port"])
        sp.smtp_username = request.form.get("smtp_username", "").strip() or None
        # Only update password if a new value provided (leave existing in place).
        new_pw = request.form.get("smtp_password")
        if new_pw:
            sp.smtp_password = new_pw
        sp.use_tls = bool(request.form.get("use_tls"))
        db.session.commit()
        _audit("sending_profile.update", f"id={sp.id}")
        flash("Sending profile updated.", "ok")
        return redirect(url_for("admin.list_sending_profiles"))
    return render_template("admin/sending_profile_form.html", sp=sp)


@admin_bp.post("/sending_profiles/<int:sp_id>/delete")
@_basic_auth_required
def delete_sending_profile(sp_id: int):
    sp = db.session.get(SendingProfile, sp_id) or abort(404)
    used_by = Campaign.query.filter_by(sending_profile_id=sp.id).count()
    if used_by:
        flash(f"Cannot delete sending profile '{sp.name}' — used by "
              f"{used_by} campaign(s).", "err")
        return redirect(url_for("admin.list_sending_profiles"))
    name = sp.name
    db.session.delete(sp)
    db.session.commit()
    _audit("sending_profile.delete", f"id={sp_id} name={name}")
    flash(f"Sending profile '{name}' deleted.", "ok")
    return redirect(url_for("admin.list_sending_profiles"))


@admin_bp.post("/sending_profiles/<int:sp_id>/test")
@_basic_auth_required
def test_sending_profile(sp_id: int):
    """Send a single test message to the operator's own address."""
    from ..mailer import send as smtp_send, MailerError
    sp = db.session.get(SendingProfile, sp_id) or abort(404)
    to = request.form["to"].strip()
    try:
        smtp_send(
            profile=sp, to_address=to, to_name=None,
            subject="CyberSense — test message",
            html_body="<p>This is a CyberSense connectivity test. Programme: simulation only.</p>",
            text_body="CyberSense connectivity test.",
        )
        flash(f"Test mail accepted by relay for {to}.", "ok")
    except MailerError as exc:
        flash(f"SMTP test failed: {exc}", "err")
    return redirect(url_for("admin.list_sending_profiles"))


# ---- Groups & targets ----
@admin_bp.get("/groups")
@_basic_auth_required
def list_groups():
    groups = Group.query.order_by(Group.name).all()
    return render_template("admin/groups.html", groups=groups)


@admin_bp.route("/groups/new", methods=["GET", "POST"])
@_basic_auth_required
def new_group():
    if request.method == "POST":
        g = Group(name=request.form["name"].strip())
        db.session.add(g)
        db.session.flush()
        _add_targets_from_bulk(g.id, request.form.get("targets", ""))
        db.session.commit()
        _audit("group.create", f"id={g.id} name={g.name}")
        flash(f"Group '{g.name}' created with {len(g.targets)} target(s).", "ok")
        return redirect(url_for("admin.edit_group", group_id=g.id))
    return render_template("admin/group_form.html", group=None, bulk="")


@admin_bp.route("/groups/<int:group_id>/edit", methods=["GET", "POST"])
@_basic_auth_required
def edit_group(group_id: int):
    g = db.session.get(Group, group_id) or abort(404)
    if request.method == "POST":
        g.name = request.form["name"].strip()
        if request.form.get("replace_targets"):
            for t in list(g.targets):
                db.session.delete(t)
            db.session.flush()
        _add_targets_from_bulk(g.id, request.form.get("targets", ""))
        db.session.commit()
        _audit("group.update", f"id={g.id}")
        flash(f"Group updated. {len(g.targets)} target(s) total.", "ok")
        return redirect(url_for("admin.edit_group", group_id=g.id))
    return render_template("admin/group_form.html", group=g, bulk="")


@admin_bp.post("/groups/<int:group_id>/delete")
@_basic_auth_required
def delete_group(group_id: int):
    g = db.session.get(Group, group_id) or abort(404)
    used_by = Campaign.query.filter_by(group_id=g.id).count()
    if used_by:
        flash(f"Cannot delete group '{g.name}' — used by {used_by} campaign(s).", "err")
        return redirect(url_for("admin.list_groups"))
    name = g.name
    db.session.delete(g)  # cascade deletes targets
    db.session.commit()
    _audit("group.delete", f"id={group_id} name={name}")
    flash(f"Group '{name}' deleted.", "ok")
    return redirect(url_for("admin.list_groups"))


@admin_bp.post("/groups/<int:group_id>/targets/<int:target_id>/exclude")
@_basic_auth_required
def toggle_exclude_target(group_id: int, target_id: int):
    t = db.session.get(Target, target_id) or abort(404)
    t.excluded = not t.excluded
    db.session.commit()
    _audit("target.toggle_exclude", f"id={t.id} excluded={t.excluded}")
    return redirect(url_for("admin.edit_group", group_id=group_id))


# ---- Email templates ----
@admin_bp.get("/templates")
@_basic_auth_required
def list_templates():
    templates = EmailTemplate.query.order_by(EmailTemplate.name).all()
    return render_template("admin/templates.html", templates=templates)


@admin_bp.route("/templates/new", methods=["GET", "POST"])
@_basic_auth_required
def new_template():
    if request.method == "POST":
        t = EmailTemplate(
            name=request.form["name"].strip(),
            subject=request.form["subject"].strip(),
            html=request.form["html"],
            text=request.form.get("text") or None,
            description=request.form.get("description") or None,
        )
        db.session.add(t)
        db.session.commit()
        _audit("template.create", f"id={t.id} name={t.name}")
        flash(f"Template '{t.name}' created.", "ok")
        return redirect(url_for("admin.edit_template", tmpl_id=t.id))
    return render_template("admin/template_form.html", t=None)


@admin_bp.route("/templates/<int:tmpl_id>/edit", methods=["GET", "POST"])
@_basic_auth_required
def edit_template(tmpl_id: int):
    t = db.session.get(EmailTemplate, tmpl_id) or abort(404)
    if request.method == "POST":
        t.name = request.form["name"].strip()
        t.subject = request.form["subject"].strip()
        t.html = request.form["html"]
        t.text = request.form.get("text") or None
        t.description = request.form.get("description") or None
        db.session.commit()
        _audit("template.update", f"id={t.id}")
        flash("Template saved.", "ok")
        return redirect(url_for("admin.edit_template", tmpl_id=t.id))
    return render_template("admin/template_form.html", t=t)


@admin_bp.post("/templates/<int:tmpl_id>/delete")
@_basic_auth_required
def delete_template(tmpl_id: int):
    t = db.session.get(EmailTemplate, tmpl_id) or abort(404)
    used_by = Campaign.query.filter_by(template_id=t.id).count()
    if used_by:
        flash(f"Cannot delete template '{t.name}' — it is referenced by "
              f"{used_by} campaign(s). Delete those campaigns first if you "
              f"truly want to remove this template.", "err")
        return redirect(url_for("admin.list_templates"))
    name = t.name
    db.session.delete(t)
    db.session.commit()
    _audit("template.delete", f"id={tmpl_id} name={name}")
    flash(f"Template '{name}' deleted.", "ok")
    return redirect(url_for("admin.list_templates"))


@admin_bp.get("/templates/<int:tmpl_id>/preview")
@_basic_auth_required
def preview_template(tmpl_id: int):
    """Render the template with sample context so the operator sees what
    a recipient would see. Uses fake RID — not a real tracking link."""
    from ..tracking import (
        render_template_for_target, rewrite_links_and_inject_pixel,
        build_click_url, build_pixel_url,
    )
    from ..config import Config
    t = db.session.get(EmailTemplate, tmpl_id) or abort(404)
    cfg = Config()
    base_url = cfg.phish_base_url
    sample_rid = "PREVIEW-RID"
    ctx = {
        "FirstName": "Mwila",
        "LastName": "Phiri",
        "Email": "mwila.phiri@example.com",
        "Position": "Senior Accountant",
        "Department": "Finance",
        "URL": build_click_url(base_url, sample_rid),
        "TrackingURL": build_pixel_url(base_url, sample_rid),
        "Domain": cfg.CYBERSENSE_DOMAIN,
    }
    rendered = render_template_for_target(t.html, ctx)
    rendered = rewrite_links_and_inject_pixel(
        rendered, base_url, sample_rid, (cfg.CYBERSENSE_DOMAIN, cfg.PHISH_HOST),
    )
    return rendered


# ---- Landing pages ----
@admin_bp.get("/landing_pages")
@_basic_auth_required
def list_landing_pages():
    pages = LandingPage.query.order_by(LandingPage.name).all()
    return render_template("admin/landing_pages.html", pages=pages)


@admin_bp.route("/landing_pages/new", methods=["GET", "POST"])
@_basic_auth_required
def new_landing_page():
    if request.method == "POST":
        lp = LandingPage(
            name=request.form["name"].strip(),
            html=request.form["html"],
            capture_submit=bool(request.form.get("capture_submit")),
            redirect_url=request.form.get("redirect_url") or None,
        )
        db.session.add(lp)
        db.session.commit()
        _audit("landing.create", f"id={lp.id} name={lp.name}")
        flash(f"Landing page '{lp.name}' created.", "ok")
        return redirect(url_for("admin.edit_landing_page", page_id=lp.id))
    return render_template("admin/landing_page_form.html", lp=None)


@admin_bp.route("/landing_pages/<int:page_id>/edit", methods=["GET", "POST"])
@_basic_auth_required
def edit_landing_page(page_id: int):
    lp = db.session.get(LandingPage, page_id) or abort(404)
    if request.method == "POST":
        lp.name = request.form["name"].strip()
        lp.html = request.form["html"]
        lp.capture_submit = bool(request.form.get("capture_submit"))
        lp.redirect_url = request.form.get("redirect_url") or None
        db.session.commit()
        _audit("landing.update", f"id={lp.id}")
        flash("Landing page saved.", "ok")
        return redirect(url_for("admin.edit_landing_page", page_id=lp.id))
    return render_template("admin/landing_page_form.html", lp=lp)


@admin_bp.post("/landing_pages/<int:page_id>/delete")
@_basic_auth_required
def delete_landing_page(page_id: int):
    lp = db.session.get(LandingPage, page_id) or abort(404)
    used_by = Campaign.query.filter_by(landing_id=lp.id).count()
    if used_by:
        flash(f"Cannot delete landing page '{lp.name}' — used by "
              f"{used_by} campaign(s).", "err")
        return redirect(url_for("admin.list_landing_pages"))
    name = lp.name
    db.session.delete(lp)
    db.session.commit()
    _audit("landing.delete", f"id={page_id} name={name}")
    flash(f"Landing page '{name}' deleted.", "ok")
    return redirect(url_for("admin.list_landing_pages"))


@admin_bp.get("/landing_pages/<int:page_id>/preview")
@_basic_auth_required
def preview_landing_page(page_id: int):
    """Render the landing page with sample context (both before- and after-submit
    variants — operator can flip via ?submitted=1).
    """
    lp = db.session.get(LandingPage, page_id) or abort(404)
    from flask import render_template_string
    ctx = {
        "FirstName": "Mwila",
        "LastName": "Phiri",
        "Email": "mwila.phiri@example.com",
        "CampaignName": "Preview campaign",
        "RID": "PREVIEW-RID",
        "ReportMailbox": current_app.config["REPORT_MAILBOX"],
        "Submitted": request.args.get("submitted") == "1",
    }
    return render_template_string(lp.html, **ctx)


def _add_targets_from_bulk(group_id: int, blob: str) -> None:
    """Parse a textarea of one-target-per-line.

    Accepts:
        email
        email,First,Last,Department,Position
    """
    for line in (blob or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        email = parts[0]
        first = parts[1] if len(parts) > 1 else ""
        last = parts[2] if len(parts) > 2 else ""
        dept = parts[3] if len(parts) > 3 else ""
        pos = parts[4] if len(parts) > 4 else ""
        if not email or "@" not in email:
            continue
        db.session.add(Target(
            group_id=group_id, email=email, first_name=first,
            last_name=last, department=dept, position=pos,
        ))
