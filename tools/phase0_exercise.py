"""Phase 0 verification: exercise the tracking pipeline and verify the
critical safety rail (passwords are NEVER persisted).

Run AFTER:
  1. The Flask app is running on http://127.0.0.1:5000
  2. The SMTP catcher is running on 127.0.0.1:2525
  3. phase0_dryrun.py has been run (so Results exist)
"""
from __future__ import annotations

import urllib.parse
import urllib.request
import sys

from cybersense.app import create_app
from cybersense.models import db, Result, Event, Campaign

BASE = "http://127.0.0.1:5000"

# A canary string we will type into the simulated login form. If this string
# ever appears anywhere in the database, the safety rail is broken.
CANARY = "DEMO-PASSWORD-MUST-NOT-PERSIST-12345"


def _http(method, path, data=None):
    url = BASE + path
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(url, data=body, method=method)
    else:
        req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, resp.read()[:200]


def main():
    app = create_app()
    with app.app_context():
        latest = Campaign.query.filter(Campaign.name.like("Phase 0 dry-run%"))\
                               .order_by(Campaign.id.desc()).first()
        if not latest:
            print("No Phase 0 dry-run campaign found — run phase0_dryrun.py first.")
            sys.exit(1)
        results = Result.query.filter_by(campaign_id=latest.id).all()
        if not results:
            print("Campaign has no results."); sys.exit(1)

        print(f"Exercising tracking endpoints against campaign {latest.id} ({latest.name})")
        print(f"  recipients: {len(results)}")

        # Use the first recipient for full open->click->submit->report flow,
        # second for open->click only, third for just open.
        flows = [
            ("FULL  (open+click+submit+report)", results[0]),
            ("CLICK (open+click only)        ", results[1] if len(results) > 1 else None),
            ("OPEN  (open only)              ", results[2] if len(results) > 2 else None),
        ]
        for label, r in flows:
            if not r:
                continue
            print(f"\n  {label}  rid={r.rid}  target={r.target.email}")
            print(f"    GET /t/{r.rid}/open.png ...")
            s, _ = _http("GET", f"/t/{r.rid}/open.png")
            print(f"      -> {s}")

            if "click" in label.lower() or "full" in label.lower():
                print(f"    GET /c/{r.rid} ...")
                s, _ = _http("GET", f"/c/{r.rid}")
                print(f"      -> {s}")

            if "full" in label.lower():
                print(f"    POST /c/{r.rid}  username + password (CANARY)")
                s, _ = _http("POST", f"/c/{r.rid}",
                             {"username": "aaron.banda@zamre.co.zm",
                              "password": CANARY})
                print(f"      -> {s}")
                print(f"    GET /r/{r.rid}  (report)")
                s, _ = _http("GET", f"/r/{r.rid}")
                print(f"      -> {s}")

        print("\n=== Dashboard state ===")
        db.session.expire_all()
        for r in Result.query.filter_by(campaign_id=latest.id).all():
            print(f"  {r.target.email:<35}  status={r.status:<10}  "
                  f"sent={'Y' if r.sent_at else '-'}  "
                  f"opened={'Y' if r.opened_at else '-'}  "
                  f"clicked={'Y' if r.clicked_at else '-'}  "
                  f"submitted={'Y' if r.submitted_at else '-'}  "
                  f"reported={'Y' if r.reported_at else '-'}")

        print("\n=== Safety rail: does CANARY appear ANYWHERE in DB? ===")
        # Scan every row of every model column that contains text.
        from sqlalchemy import inspect
        from cybersense.models import (
            db as _db, Result as _R, Event as _E, Target as _T,
            EmailTemplate as _ET, LandingPage as _LP, SendingProfile as _SP,
            Group as _G, Campaign as _C, AuditLog as _A,
        )
        found = []
        for model in (_R, _E, _T, _ET, _LP, _SP, _G, _C, _A):
            cols = [c.name for c in inspect(model).columns
                    if c.type.python_type in (str, type(None))]
            for row in model.query.all():
                for col in cols:
                    val = getattr(row, col, None)
                    if val and CANARY in str(val):
                        found.append(f"{model.__name__}.{col} (id={row.id})")
        if found:
            print(f"  FAIL — found in: {found}")
            sys.exit(2)
        else:
            print("  PASS — canary password not stored in any column of any row.")


if __name__ == "__main__":
    main()
