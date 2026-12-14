"""One-time password links (AUTH-01 set password, AUTH-05 reset password)."""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutil import utcnow
from app.models import PasswordToken, User


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(db: Session, user: User, purpose: str) -> str:
    """Create a new link token for the user. Older unused links of that user stop working."""
    now = utcnow()
    db.execute(update(PasswordToken).where(PasswordToken.user_id == user.id, PasswordToken.used_at.is_(None)).values(used_at=now))
    raw = secrets.token_urlsafe(32)
    lifetime = timedelta(minutes=settings.reset_password_minutes) if purpose == "reset" else timedelta(hours=settings.set_password_hours)
    db.add(PasswordToken(user_id=user.id, token_hash=_hash(raw), purpose=purpose, expires_at=now + lifetime))
    return raw


def consume(db: Session, raw: str) -> PasswordToken | None:
    """Mark the token used and return it, or None when it is unknown, used or expired."""
    token = db.scalar(select(PasswordToken).where(PasswordToken.token_hash == _hash(raw or "")))
    if token is None or token.used_at is not None or token.expires_at <= utcnow():
        return None
    token.used_at = utcnow()
    return token
