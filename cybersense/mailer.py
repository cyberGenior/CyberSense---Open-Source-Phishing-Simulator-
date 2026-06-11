"""SMTP send abstraction.

In production this connects to the configured SMTP relay.
In Windows-local dev, point at a catch-all like Papercut SMTP or
smtp4dev (https://github.com/rnwood/smtp4dev) so no mail leaves the machine.
"""
from __future__ import annotations

import smtplib
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Optional

from .models import SendingProfile


class MailerError(RuntimeError):
    pass


def send(
    profile: SendingProfile,
    to_address: str,
    to_name: Optional[str],
    subject: str,
    html_body: str,
    text_body: Optional[str] = None,
) -> str:
    """Send a single message. Returns the Message-ID."""
    msg = EmailMessage()
    msg["From"] = profile.from_address
    msg["To"] = formataddr((to_name or "", to_address))
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain="cybersense.local")
    # Header marker so SOC can identify simulated mail in headers.
    msg["X-CyberSense-Simulation"] = "true"

    msg.set_content(text_body or "This message requires an HTML-capable mail client.")
    msg.add_alternative(html_body, subtype="html")

    # Encryption mode — inferred from port so the "STARTTLS" checkbox does
    # the right thing on both submission ports:
    #   port 465 + use_tls=True  → SMTPS (implicit SSL from byte 1)
    #   port 587 (or any other) + use_tls=True → SMTP + STARTTLS upgrade
    #   use_tls=False            → plain SMTP (dev catcher only)
    use_implicit_ssl = bool(profile.use_tls) and int(profile.smtp_port) == 465

    try:
        if use_implicit_ssl:
            with smtplib.SMTP_SSL(profile.smtp_host, profile.smtp_port, timeout=30) as smtp:
                if profile.smtp_username:
                    smtp.login(profile.smtp_username, profile.smtp_password or "")
                smtp.send_message(msg)
        elif profile.use_tls:
            with smtplib.SMTP(profile.smtp_host, profile.smtp_port, timeout=30) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                if profile.smtp_username:
                    smtp.login(profile.smtp_username, profile.smtp_password or "")
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(profile.smtp_host, profile.smtp_port, timeout=30) as smtp:
                if profile.smtp_username:
                    smtp.login(profile.smtp_username, profile.smtp_password or "")
                smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise MailerError(str(exc)) from exc

    return msg["Message-ID"]
