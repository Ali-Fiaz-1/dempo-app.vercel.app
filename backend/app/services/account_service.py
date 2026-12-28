"""Account actions: set/reset/change password, deactivate users, protect the last Super Admin.

All of these also end the user's other sessions (refresh tokens revoked, token version raised).
"""

import secrets
import string
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import PASSWORD_RULE_TEXT, hash_password, is_strong_password, verify_password
from app.core.timeutil import utcnow
from app.models import RefreshToken, Role, User
from app.schemas.auth import TokenPair
from app.services import audit, auth_service, email, mfa_service, tokens

INVALID_LINK = "This link is invalid or has expired. Please request a new one."
SUPER_ADMIN = "super_admin"


def revoke_sessions(db: Session, user: User) -> None:
    """Sign the user out everywhere: old access tokens stop working and refresh tokens are revoked."""
    user.token_version += 1
    db.execute(
        update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow())
    )


def require_strong_password(password: str) -> None:
    if not is_strong_password(password):
        raise HTTPException(422, PASSWORD_RULE_TEXT)


def send_set_password(db: Session, user: User) -> bool:
    raw = tokens.issue(db, user, "set")
    return email.send_set_password_email(user.email, user.full_name, raw)


# ---------------------------------------------------------------- account activation (new accounts)

ACTIVATION_PROBLEM = "These details do not match the activation link. Check the e-mail address and the temporary password."
_NO_LOOK_ALIKES = "".join(ch for ch in string.ascii_letters + string.digits if ch not in "O0oIl1")


def generate_temporary_password() -> str:
    """12 characters with upper case, lower case and digits, without letters that look alike."""
    pools = [string.ascii_uppercase.translate(str.maketrans("", "", "OIl")), string.ascii_lowercase.translate(str.maketrans("", "", "ol")), "23456789"]
    chars = [secrets.choice(pool) for pool in pools] + [secrets.choice(_NO_LOOK_ALIKES) for _ in range(9)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def invite(
    db: Session, user: User, *, temporary_password: str | None = None, new_temporary_password: bool = False, email_the_password: bool = False
) -> tuple[bool, str | None]:
    """Make the account wait for activation and e-mail the activation link (24 hours, works once).

    Returns (email sent, the temporary password when the server made one). The password is not in the e-mail unless asked:
    the administrator hands it over in person. Nothing is stored in plain text.
    """
    generated: str | None = None
    if temporary_password is not None:
        require_strong_password(temporary_password)
        user.password_hash = hash_password(temporary_password)
    elif new_temporary_password or not user.password_hash:
        generated = generate_temporary_password()
        user.password_hash = hash_password(generated)
    user.activation_pending = True
    raw = tokens.issue(db, user, "activate")
    shown = temporary_password or generated if email_the_password else None
    sent = email.send_activation_email(user.email, user.full_name, raw, shown)
    return sent, generated


def _count_failure(db: Session, user: User, request: Request | None) -> None:
    user.failed_login_count += 1
    if user.failed_login_count >= settings.login_max_attempts:
        user.locked_until = utcnow() + timedelta(minutes=settings.login_lock_minutes)
        user.failed_login_count = 0
    audit.record(db, "activation_failed", user=user, request=request)
    db.commit()


def check_activation(db: Session, raw_token: str, address: str, temporary_password: str, request: Request | None):
    """The link, the e-mail address it was sent to and the temporary password must all match. Nothing is used up yet."""
    token = tokens.peek(db, raw_token, "activate")
    user = db.get(User, token.user_id) if token else None
    if user is None or not user.is_active or not user.activation_pending:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_LINK)
    if user.locked_until and user.locked_until > utcnow():
        raise HTTPException(status.HTTP_423_LOCKED, "Too many wrong tries. Try again later.")
    if address.strip().lower() != user.email.lower() or not verify_password(temporary_password, user.password_hash):
        _count_failure(db, user, request)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, ACTIVATION_PROBLEM)
    return token, user


def activation_start(db: Session, raw_token: str, address: str, temporary_password: str, request: Request | None) -> dict:
    """Step 1: the details are right, so show the key for the authenticator app."""
    _token, user = check_activation(db, raw_token, address, temporary_password, request)
    user.totp_enabled_at = None
    setup = mfa_service.begin_setup(db, user)
    return {**setup, "full_name": user.full_name}


def activation_complete(
    db: Session, raw_token: str, address: str, temporary_password: str, new_password: str, code: str, request: Request | None
) -> tuple[User, list[str], TokenPair]:
    """Step 2: own password + first code from the authenticator app. The link is used up and the person is signed in."""
    token, user = check_activation(db, raw_token, address, temporary_password, request)
    require_strong_password(new_password)
    if new_password == temporary_password:
        raise HTTPException(422, "Choose a different password from the temporary one.")
    codes = mfa_service.enable(db, user, code, request, commit=False)
    user.password_hash = hash_password(new_password)
    user.activation_pending = False
    token.used_at = utcnow()
    revoke_sessions(db, user)
    audit.record(db, "account_activated", user=user, entity="user", entity_id=user.id, request=request)
    pair = auth_service.complete_login(db, user, False, request, second_step=True)
    return user, codes, pair


def forgot_password(db: Session, address: str, request: Request | None) -> None:
    """AUTH-05. Always behaves the same, so nobody can find out which emails have accounts."""
    user = db.scalar(select(User).where(User.email == address.strip().lower()))
    if user is None or not user.is_active:
        return
    raw = tokens.issue(db, user, "reset")
    audit.record(db, "password_reset_requested", user=user, request=request)
    db.commit()
    email.send_reset_password_email(user.email, user.full_name, raw)


def reset_password(db: Session, raw_token: str, new_password: str, request: Request | None) -> None:
    """Uses a set-password or reset-password link. The link works once."""
    require_strong_password(new_password)
    token = tokens.consume(db, raw_token)
    if token is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_LINK)
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_LINK)
    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    revoke_sessions(db, user)
    audit.record(db, "password_set" if token.purpose == "set" else "password_reset", user=user, request=request)
    db.commit()


def change_password(db: Session, user: User, current: str, new: str, request: Request | None) -> TokenPair:
    """AUTH-06. Needs the current password. Returns fresh tokens so this device stays signed in."""
    if not verify_password(current, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is not correct.")
    require_strong_password(new)
    user.password_hash = hash_password(new)
    revoke_sessions(db, user)
    new_tokens = auth_service.issue_tokens(db, user, remember_me=False)
    audit.record(db, "password_changed", user=user, request=request)
    db.commit()
    return new_tokens


def other_active_super_admins(db: Session, user: User) -> int:
    return db.scalar(
        select(func.count())
        .select_from(User)
        .join(Role, User.role_id == Role.id)
        .where(Role.key == SUPER_ADMIN, User.is_active.is_(True), User.id != user.id)
    ) or 0


def ensure_not_last_super_admin(db: Session, user: User, action: str) -> None:
    if user.role and user.role.key == SUPER_ADMIN and user.is_active and other_active_super_admins(db, user) == 0:
        raise HTTPException(status.HTTP_409_CONFLICT, f"You cannot {action} the only active Super Admin.")
