"""Tiny SMTP catcher for Phase 0 dry-run.

Listens on 127.0.0.1:2525 and writes every received message to
`instance/caught_mail/<timestamp>_<to>.eml`. Nothing leaves the machine.

Run:    python tools/smtp_catcher.py
Stop:   Ctrl+C
"""
from __future__ import annotations

import re
import threading
from datetime import datetime
from pathlib import Path

from aiosmtpd.controller import Controller


OUT_DIR = Path(__file__).resolve().parent.parent / "instance" / "caught_mail"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._@-]+", "_", name)[:80]


class CatchAllHandler:
    async def handle_DATA(self, server, session, envelope) -> str:
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        rcpts = ",".join(envelope.rcpt_tos) or "unknown"
        path = OUT_DIR / f"{ts}_{_safe(rcpts)}.eml"
        path.write_bytes(envelope.content)
        print(f"[catch] {len(envelope.content)} bytes  to={rcpts}  -> {path.name}",
              flush=True)
        return "250 Message accepted for delivery"


def main() -> None:
    handler = CatchAllHandler()
    controller = Controller(handler, hostname="127.0.0.1", port=2525)
    controller.start()
    print(f"[catcher] listening on 127.0.0.1:2525  -> {OUT_DIR}", flush=True)
    stop = threading.Event()
    try:
        stop.wait()
    except KeyboardInterrupt:
        pass
    finally:
        controller.stop()
        print("[catcher] stopped", flush=True)


if __name__ == "__main__":
    main()
