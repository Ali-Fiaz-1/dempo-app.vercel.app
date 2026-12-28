"""Two-step sign-in with an authenticator app (TOTP, RFC 6238), built on the standard library.

- Setup: the server makes a secret (stored encrypted) and shows it once; the account is protected only after the user types
  a valid code ("enable"), so a half-finished setup can never lock anyone out.
- Sign-in: a correct password does not give tokens when 2-step is on. It gives a short "mfa" token (5 minutes); the 6-digit
  code (or a one-time recovery code) turns it into the normal tokens. Wrong codes count like wrong passwords (lock after N).
- A code can be used once (the time step is remembered), so a code seen over a shoulder cannot be replayed.
- Recovery: 8 one-time codes are shown once at enable time and stored only as hashes. A Super Admin can reset anyone's 2-step.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
import uuid
from datetime import timedelta
from urllib.parse import quote

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import TokenError, _encode, decode_token, decrypt_value, encrypt_value, verify_password
from app.core.timeutil import utcnow
from app.models import User
from app.services import audit

STEP = 30
DIGITS = 6
WINDOW = 1  # accept the previous and the next 30 s step too (clock drift)
RECOVERY_COUNT = 8
ISSUER = "DEMPO"
MFA_TOKEN_MINUTES = 5


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def code_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**DIGITS)
    return str(value).zfill(DIGITS)


def current_step(now: float | None = None) -> int:
    return int((now if now is not None else time.time()) // STEP)


def _secret_of(user: User) -> str | None:
    return decrypt_value(user.totp_secret_encrypted) if user.totp_secret_encrypted else None


def _clean(code: str) -> str:
    return "".join(ch for ch in code if ch.isalnum()).lower()


def _hash(code: str) -> str:
    return hashlib.sha256(_clean(code).encode()).hexdigest()


def check_totp(user: User, code: str) -> bool:
    """True when the 6 digits are right for now, and not used before. Remembers the step."""
    secret = _secret_of(user)
    digits = "".join(ch for ch in code if ch.isdigit())
    if not secret or len(digits) != DIGITS:
        return False
    now = current_step()
    for step in range(now - WINDOW, now + WINDOW + 1):
        if hmac.compare_digest(code_at(secret, step), digits) and step > (user.totp_last_step or 0):
            user.totp_last_step = step
            return True
    return False


def check_recovery(user: User, code: str) -> bool:
    hashes = list(user.totp_recovery or [])
    wanted = _hash(code)
    for stored in hashes:
        if hmac.compare_digest(stored, wanted):
            hashes.remove(stored)
            user.totp_recovery = hashes  # a new list, so the change is saved
            return True
    return False


def check_code(user: User, code: str) -> bool:
    return check_totp(user, code) or check_recovery(user, code)


# ---------------------------------------------------------------- setup


def begin_setup(db: Session, user: User) -> dict:
    if user.totp_enabled_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-step sign-in is already on. Turn it off first to set it up again.")
    secret = new_secret()
    user.totp_secret_encrypted = encrypt_value(secret)
    user.totp_last_step = 0
    db.commit()
    label = quote(f"{ISSUER}:{user.email}")
    uri = f"otpauth://totp/{label}?secret={secret}&issuer={ISSUER}&algorithm=SHA1&digits={DIGITS}&period={STEP}"
    return {"secret": secret, "otpauth_uri": uri}


def enable(db: Session, user: User, code: str, request: Request | None, *, commit: bool = True) -> list[str]:
    if user.totp_enabled_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-step sign-in is already on.")
    if not _secret_of(user):
        raise HTTPException(status.HTTP_409_CONFLICT, "Start the setup first.")
    if not check_totp(user, code):
        raise HTTPException(422, "That code is not right. Check the code in your app and try again.")
    codes = [f"{secrets.token_hex(3)}-{secrets.token_hex(3)}" for _ in range(RECOVERY_COUNT)]
    user.totp_recovery = [_hash(c) for c in codes]
    user.totp_enabled_at = utcnow()
    audit.record(db, "mfa_enabled", user=user, entity="user", entity_id=user.id, request=request)
    if commit:
        db.commit()
    return codes


def clear(user: User) -> None:
    user.totp_secret_encrypted = None
    user.totp_enabled_at = None
    user.totp_last_step = 0
    user.totp_recovery = []


def disable(db: Session, user: User, password: str, code: str, request: Request | None) -> None:
    if not user.totp_enabled_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Two-step sign-in is not on.")
    if not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your password is not right.")
    if not check_code(user, code):
        raise HTTPException(422, "That code is not right.")
    clear(user)
    audit.record(db, "mfa_disabled", user=user, entity="user", entity_id=user.id, request=request)
    db.commit()


def admin_reset(db: Session, actor: User, user: User, request: Request | None) -> None:
    clear(user)
    audit.record(db, "mfa_reset", user=actor, entity="user", entity_id=user.id, request=request)
    db.commit()


# ---------------------------------------------------------------- sign-in


def make_token(user: User) -> str:
    return _encode({"sub": str(user.id), "type": "mfa"}, timedelta(minutes=MFA_TOKEN_MINUTES))


def user_for_token(db: Session, token: str) -> User:
    try:
        payload = decode_token(token, "mfa")
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (TokenError, KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The sign-in took too long. Sign in again.") from exc
    if user is None or not user.is_active or user.role is None or not user.totp_enabled_at:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The sign-in took too long. Sign in again.")
    return user


def verify_login_code(db: Session, user: User, code: str, request: Request | None) -> None:
    now = utcnow()
    if user.locked_until and user.locked_until > now:
        raise HTTPException(status.HTTP_423_LOCKED, "Account locked after too many failed attempts. Try again later.")
    if check_code(user, code):
        return
    user.failed_login_count += 1
    reason = "mfa_wrong"
    if user.failed_login_count >= settings.login_max_attempts:
        user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
        user.failed_login_count = 0
        reason = "mfa_wrong_locked"
    audit.record(db, "login_failed", user=user, details={"reason": reason}, request=request)
    db.commit()
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "That code is not right.")


__all__ = ["check_code", "current_step", "code_at"]
