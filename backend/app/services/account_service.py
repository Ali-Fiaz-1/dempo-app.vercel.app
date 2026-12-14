"""Account actions: set/reset/change password, deactivate users, protect the last Super Admin.

All of these also end the user's other sessions (refresh tokens revoked, token version raised).
"""

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.security import PASSWORD_RULE_TEXT, hash_password, is_strong_password, verify_password
from app.core.timeutil import utcnow
from app.models import RefreshToken, Role, User
from app.schemas.auth import TokenPair
from app.services import audit, auth_service, email, tokens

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
