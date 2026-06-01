"""Flask application factory and CLI commands."""
from __future__ import annotations

import click
import logging
import secrets
from flask import Flask, abort, render_template, jsonify
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
from sqlalchemy import text

from .config import Config, is_killswitch_active
from .models import db, User

csrf = CSRFProtect()


def create_app(config_object: Config | None = None) -> Flask:
    load_dotenv()
    app = Flask(
        __name__,
        instance_relative_config=False,
        template_folder="templates",
        static_folder="static",
    )
    cfg = config_object or Config()
    app.config.from_object(cfg)

    # Ensure instance dir exists for SQLite + killswitch file
    instance_dir = Config.KILLSWITCH_FILE.parent
    instance_dir.mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    # Flask-Login setup
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "admin.login"
    login_manager.login_message = "Please sign in to continue."
    login_manager.login_message_category = "err"

    @login_manager.user_loader
    def _load_user(user_id: str):
        # Two account types share the same login system:
        #   - operator (User)        : id is bare int as string, e.g. "1"
        #   - learner  (Target)      : id is prefixed "t:<n>", e.g. "t:5"
        from .models import Target
        try:
            if user_id and user_id.startswith("t:"):
                return db.session.get(Target, int(user_id[2:]))
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # CSRF protection on every POST/PUT/PATCH/DELETE.
    csrf.init_app(app)

    # Killswitch gate — applies to every request to phish endpoints.
    @app.before_request
    def _check_killswitch():
        from flask import request
        if is_killswitch_active() and request.path.startswith(("/t/", "/c/", "/r/")):
            abort(410, description="Programme paused.")

    # Blueprints
    from .blueprints.admin import admin_bp
    from .blueprints.phish import phish_bp
    from .blueprints.learn import learn_bp
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(phish_bp)
    app.register_blueprint(learn_bp, url_prefix="/learn")
    # Phish endpoints are PUBLIC — recipients have no session, so CSRF
    # tokens cannot be issued. Exempt the whole blueprint.
    csrf.exempt(phish_bp)

    # Error handlers — never leak tracebacks in production.
    @app.errorhandler(404)
    def _not_found(e):
        return render_template("admin/error.html", code=404,
                               message="Page not found."), 404

    @app.errorhandler(403)
    def _forbidden(e):
        return render_template("admin/error.html", code=403,
                               message="Forbidden."), 403

    @app.errorhandler(500)
    def _server_error(e):
        app.logger.exception("Unhandled 500")
        return render_template("admin/error.html", code=500,
                               message="Server error. The incident has been logged."), 500

    # Health endpoint — exercises the DB so a corrupt DB trips the healthcheck.
    # Make branding available to every template
    @app.context_processor
    def _inject_branding():
        return {
            "ORG_NAME": app.config.get("ORG_NAME", "Your Organisation"),
            "ORG_SHORT": app.config.get("ORG_SHORT", "Your Org"),
        }

    @app.get("/healthz")
    def _healthz():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok"}), 200
        except Exception as exc:
            app.logger.exception("Healthcheck failed")
            return jsonify({"status": "fail", "error": str(exc)[:200]}), 503

    # On startup, ensure the default admin user exists (idempotent).
    with app.app_context():
        try:
            _ensure_default_user(app, cfg)
        except Exception:
            # Tables may not exist yet on a brand-new container; entrypoint
            # runs db-init right after this. We retry from CLI in that case.
            pass

    _register_cli(app)
    _start_background_scheduler(app)
    return app


def _ensure_default_user(app: Flask, cfg: Config) -> None:
    """Create the default admin user on first boot, idempotent.

    Password source (highest priority first):
      1. ADMIN_PASSWORD env var (then forced to be changed on first login)
      2. A random 16-char password, printed once to the log
    """
    if User.query.count() > 0:
        return
    username = (cfg.ADMIN_USERNAME or "admin").strip()
    pw = (cfg.ADMIN_PASSWORD or "").strip()
    generated = False
    if not pw or pw == "change-me-on-first-login":
        pw = secrets.token_urlsafe(12)
        generated = True
    u = User(username=username, role="admin", must_change_password=True)
    u.set_password(pw)
    # set_password() clears must_change_password — restore it for the default
    u.must_change_password = True
    db.session.add(u)
    db.session.commit()
    if generated:
        app.logger.warning(
            "=" * 70 + "\n"
            f"  DEFAULT ADMIN USER CREATED\n"
            f"  username: {username}\n"
            f"  password: {pw}\n"
            "  Sign in with these credentials. You will be forced to change\n"
            "  the password on first login. This password is shown ONCE.\n"
            + "=" * 70)
    else:
        app.logger.info(
            f"Default admin user '{username}' created from ADMIN_PASSWORD env. "
            "Will be forced to change password on first login."
        )


def _start_background_scheduler(app: Flask) -> None:
    """Start an in-process scheduler that drains 'pending' Results whose
    scheduled_at has passed. Safe to call multiple times — uses a sentinel
    on the app to avoid duplicate registration under the dev reloader."""
    if app.config.get("_BG_SCHEDULER_STARTED"):
        return
    from apscheduler.schedulers.background import BackgroundScheduler
    from .scheduler import send_due_results
    sched = BackgroundScheduler(daemon=True)
    sched.add_job(lambda: send_due_results(app),
                  trigger="interval", seconds=20,
                  id="send_due_results", max_instances=1, coalesce=True)
    sched.start()
    app.config["_BG_SCHEDULER_STARTED"] = True
    app.config["_BG_SCHEDULER"] = sched


def _register_cli(app: Flask) -> None:
    @app.cli.command("db-init")
    def db_init() -> None:
        """Create all database tables."""
        with app.app_context():
            db.create_all()
            click.echo("Database initialized.")

    @app.cli.command("db-migrate")
    def db_migrate() -> None:
        """Apply additive schema changes — works on SQLite and Postgres.
        New LMS tables are created by db.create_all(); legacy columns
        backfilled below."""
        from sqlalchemy import text, inspect
        with app.app_context():
            db.create_all()  # creates anything new (LMS tables included)
            insp = inspect(db.engine)

            def _has(table: str, col: str) -> bool:
                return col in {c["name"] for c in insp.get_columns(table)}

            with db.engine.begin() as conn:
                if not _has("campaigns", "send_window_minutes"):
                    conn.execute(text(
                        "ALTER TABLE campaigns ADD COLUMN send_window_minutes "
                        "INTEGER NOT NULL DEFAULT 0"))
                    click.echo("  + campaigns.send_window_minutes")
                if not _has("results", "scheduled_at"):
                    conn.execute(text(
                        "ALTER TABLE results ADD COLUMN scheduled_at DATETIME"))
                    click.echo("  + results.scheduled_at")
                if not _has("campaigns", "prelaunch_completed_at"):
                    conn.execute(text(
                        "ALTER TABLE campaigns ADD COLUMN prelaunch_completed_at DATETIME"))
                    click.echo("  + campaigns.prelaunch_completed_at")
                if not _has("campaigns", "prelaunch_by"):
                    conn.execute(text(
                        "ALTER TABLE campaigns ADD COLUMN prelaunch_by VARCHAR(80)"))
                    click.echo("  + campaigns.prelaunch_by")
                if not _has("campaigns", "prelaunch_data"):
                    conn.execute(text(
                        "ALTER TABLE campaigns ADD COLUMN prelaunch_data TEXT"))
                    click.echo("  + campaigns.prelaunch_data")
            click.echo("Migration complete.")

    @app.cli.command("ensure-admin")
    def ensure_admin() -> None:
        """Create the default admin user if none exist (idempotent)."""
        with app.app_context():
            cfg = Config()
            _ensure_default_user(app, cfg)
            click.echo(f"Users in DB: {User.query.count()}")

    @app.cli.command("backup-db")
    @click.option("--out-dir", default=None,
                  help="Override the default backups directory.")
    def backup_db(out_dir: str | None) -> None:
        """Take a consistent snapshot of the SQLite DB.

        Writes to /app/backups/cybersense-YYYYMMDD-HHMMSS.sqlite by default,
        or to --out-dir if given. The /app/backups folder should be mounted
        from a host volume so the file survives even if the data volume is
        wiped.
        """
        import shutil
        import sqlite3
        from datetime import datetime as _dt
        from pathlib import Path as _Path

        with app.app_context():
            uri = app.config["SQLALCHEMY_DATABASE_URI"]
            if not uri.startswith("sqlite:///"):
                raise click.ClickException(
                    f"backup-db only supports SQLite URIs; got {uri!r}")
            src = _Path(uri[len("sqlite:///"):])
            if not src.exists():
                raise click.ClickException(f"DB file not found: {src}")
            dest_dir = _Path(out_dir) if out_dir else _Path("/app/backups")
            try:
                dest_dir.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                # Fallback for non-Docker dev: write to instance/backups
                dest_dir = src.parent / "backups"
                dest_dir.mkdir(parents=True, exist_ok=True)
            stamp = _dt.utcnow().strftime("%Y%m%d-%H%M%S")
            dest = dest_dir / f"cybersense-{stamp}.sqlite"
            # Use the SQLite backup API for a consistent online snapshot
            # (safer than file-copy because writes may be in-flight).
            src_conn = sqlite3.connect(str(src))
            dst_conn = sqlite3.connect(str(dest))
            with dst_conn:
                src_conn.backup(dst_conn)
            src_conn.close(); dst_conn.close()
            size_kb = dest.stat().st_size // 1024
            click.echo(f"Wrote {dest}  ({size_kb} KB)")

    @app.cli.command("list-backups")
    @click.option("--dir", "backup_dir", default="/app/backups",
                  help="Backup directory to list.")
    def list_backups(backup_dir: str) -> None:
        from pathlib import Path as _Path
        d = _Path(backup_dir)
        if not d.exists():
            click.echo(f"No backup directory at {d}")
            return
        files = sorted(d.glob("cybersense-*.sqlite"), key=lambda p: p.stat().st_mtime)
        if not files:
            click.echo(f"(empty: no backups in {d})")
            return
        click.echo(f"Backups in {d}:")
        for f in files:
            size_kb = f.stat().st_size // 1024
            click.echo(f"  {f.name}    {size_kb:>6} KB")

    @app.cli.command("restore-db")
    @click.argument("backup_path")
    @click.confirmation_option(
        prompt="This OVERWRITES the live DB with the backup. Continue?")
    def restore_db(backup_path: str) -> None:
        """Restore the live DB from a backup file. DESTRUCTIVE."""
        import shutil
        from pathlib import Path as _Path

        with app.app_context():
            uri = app.config["SQLALCHEMY_DATABASE_URI"]
            if not uri.startswith("sqlite:///"):
                raise click.ClickException("restore-db only supports SQLite")
            target = _Path(uri[len("sqlite:///"):])
            src = _Path(backup_path)
            if not src.exists():
                raise click.ClickException(f"Backup not found: {src}")

            # Safety snapshot of the current DB before we overwrite
            if target.exists():
                safety = target.with_suffix(
                    f".pre-restore-{__import__('time').strftime('%Y%m%d-%H%M%S')}.sqlite")
                shutil.copy2(target, safety)
                click.echo(f"Saved pre-restore snapshot to {safety}")
            shutil.copy2(src, target)
            click.echo(f"Restored {src} -> {target}. "
                       "Restart the container to be safe: "
                       "docker compose restart cybersense")

    @app.cli.command("killswitch")
    @click.argument("action", type=click.Choice(["on", "off", "status"]))
    def killswitch(action: str) -> None:
        """Toggle the programme kill-switch."""
        path = Config.KILLSWITCH_FILE
        if action == "on":
            path.touch()
            click.echo("Kill-switch ENGAGED. All phish endpoints return 410.")
        elif action == "off":
            if path.exists():
                path.unlink()
            click.echo("Kill-switch released.")
        else:
            state = "ENGAGED" if path.exists() else "off"
            click.echo(f"Kill-switch: {state}")
