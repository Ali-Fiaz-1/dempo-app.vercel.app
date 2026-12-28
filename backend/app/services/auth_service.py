"""Login, token refresh and logout.

Login follows the FYP decision table (Figure 23) plus the lock-out of AUTH-03:
  1. user exists          -> otherwise "Invalid email or password"
  2. account not locked   -> otherwise "Account locked"
  3. password correct     -> otherwise count the failure; lock after N failures
  4. account active       -> otherwise "Account deactivated"
  5. role assigned        -> otherwise "No role assigned"
"""

import uuid
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.core.timeutil import utcnow
from app.models import RefreshToken, User
from app.schemas.auth import TokenPair
from app.services import audit

INVALID_CREDENTIALS = "Invalid email or password."


def issue_tokens(db: Session, user: User, remember_me: bool) -> TokenPair:
    access, expires_in = create_access_token(user.id, user.role.key, user.token_version)
    days = settings.refresh_token_remember_days if remember_me else settings.refresh_token_days
    jti = uuid.uuid4()
    now = utcnow()
    db.add(
        RefreshToken(
            id=jti, user_id=user.id, remember_me=remember_me, created_at=now, expires_at=now + timedelta(days=days)
        )
    )
    return TokenPair(access_token=access, refresh_token=create_refresh_token(user.id, jti, days), expires_in=expires_in)


def login(db: Session, email: str, password: str, remember_me: bool, request: Request | None) -> tuple[User, TokenPair | None]:
    """Checks the password. Returns no tokens when the user has two-step sign-in: the code comes next (see complete_login)."""
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    now = utcnow()

    if user is None:
        audit.record(db, "login_failed", actor_email=email, details={"reason": "unknown_email"}, request=request)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    if user.locked_until and user.locked_until > now:
        minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        audit.record(db, "login_failed", user=user, details={"reason": "locked"}, request=request)
        db.commit()
        raise HTTPException(
            status.HTTP_423_LOCKED,
            f"Account locked after too many failed attempts. Try again in {minutes} minute(s).",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        reason = "wrong_password"
        if user.failed_login_count >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
            user.failed_login_count = 0
            reason = "wrong_password_locked"
        audit.record(db, "login_failed", user=user, details={"reason": reason}, request=request)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    if not user.is_active:
        audit.record(db, "login_failed", user=user, details={"reason": "inactive"}, request=request)
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is deactivated. Contact your administrator.")

    if user.activation_pending:
        audit.record(db, "login_failed", user=user, details={"reason": "not_activated"}, request=request)
        db.commit()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Your account is not activated yet. Open the activation link from your e-mail (it works for 24 hours). "
            "If it has expired, ask your administrator to send a new one.",
        )

    if user.role is None:
        audit.record(db, "login_failed", user=user, details={"reason": "no_role"}, request=request)
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No role is assigned to this account. Contact your administrator.")

    if user.totp_enabled_at:
        return user, None
    return user, complete_login(db, user, remember_me, request)


def complete_login(db: Session, user: User, remember_me: bool, request: Request | None, *, second_step: bool = False) -> TokenPair:
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    tokens = issue_tokens(db, user, remember_me)
    audit.record(db, "login_success", user=user, details={"remember_me": remember_me, "two_step": second_step}, request=request)
    db.commit()
    return tokens


def refresh(db: Session, refresh_token: str) -> TokenPair:
    try:
        payload = decode_token(refresh_token, "refresh")
        jti = uuid.UUID(payload["jti"])
    except (TokenError, KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.") from exc

    stored = db.get(RefreshToken, jti)
    now = utcnow()
    if stored is None or stored.revoked_at is not None or stored.expires_at <= now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.")

    user = db.get(User, stored.user_id)
    if user is None or not user.is_active or user.role is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.")

    # Rotate: the old refresh token can be used only once.
    stored.revoked_at = now
    tokens = issue_tokens(db, user, stored.remember_me)
    db.commit()
    return tokens


def logout(db: Session, refresh_token: str, request: Request | None) -> None:
    try:
        payload = decode_token(refresh_token, "refresh")
        stored = db.get(RefreshToken, uuid.UUID(payload["jti"]))
    except (TokenError, KeyError, ValueError):
        return
    if stored and stored.revoked_at is None:
        stored.revoked_at = utcnow()
        user = db.get(User, stored.user_id)
        audit.record(db, "logout", user=user, request=request)
        db.commit()
