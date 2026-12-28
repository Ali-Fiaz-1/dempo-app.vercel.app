"""Sending email (account set-up and password reset).

With SMTP_HOST set, emails are sent through that SMTP server. Without it they are only written to the log
(development and staging), and kept in `outbox` so tests and developers can read the link.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("dempo.email")

# The last emails handled by this process (not a database; cleared on restart).
outbox: list[dict[str, str]] = []


def send_email(to: str, subject: str, body: str) -> bool:
    """Returns True when the email was handed to an SMTP server, False when it was only logged or failed."""
    outbox.append({"to": to, "subject": subject, "body": body})
    del outbox[:-50]

    if not settings.smtp_host:
        logger.warning("Email not sent (no SMTP configured). To: %s | Subject: %s\n%s", to, subject, body)
        return False

    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            smtp.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not send email to %s", to)
        return False


def link(path: str, token: str) -> str:
    """Link into the web app (it uses # routes): /#/set-password?token=..."""
    return f"{settings.app_base_url.rstrip('/')}/#/{path}?token={token}"


def send_set_password_email(to: str, full_name: str, token: str) -> bool:
    hours = settings.set_password_hours
    return send_email(
        to,
        "Welcome to DEMPO: set your password",
        f"Hello {full_name},\n\nAn account was created for you in DEMPO. Set your password with this link "
        f"(valid for {hours} hours, works once):\n\n{link('set-password', token)}\n\n"
        "If you did not expect this email, you can ignore it.",
    )


def send_activation_email(to: str, full_name: str, token: str, temporary_password: str | None = None) -> bool:
    hours = settings.activation_hours
    password_line = (
        f"Your temporary password: {temporary_password}\n\n"
        if temporary_password
        else "Your administrator will give you your temporary password.\n\n"
    )
    return send_email(
        to,
        "Welcome to DEMPO: activate your account",
        f"Hello {full_name},\n\nAn account was created for you in DEMPO. Your user name is this e-mail address: {to}\n\n"
        f"{password_line}"
        f"Open this link within {hours} hours (it works once, and only for this e-mail address) to activate your account:\n\n"
        f"{link('activate', token)}\n\n"
        "You will choose your own password and connect the Google Authenticator app. After that, every sign-in asks for a 6-digit code.\n\n"
        "If you did not expect this email, you can ignore it.",
    )


def send_reset_password_email(to: str, full_name: str, token: str) -> bool:
    minutes = settings.reset_password_minutes
    return send_email(
        to,
        "DEMPO: reset your password",
        f"Hello {full_name},\n\nUse this link to choose a new password (valid for {minutes} minutes, works once):\n\n"
        f"{link('reset-password', token)}\n\nIf you did not ask for this, you can ignore this email; "
        "your password has not changed.",
    )
