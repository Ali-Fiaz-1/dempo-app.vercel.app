"""Shared dependencies: current user, permission checks and branch scope (AUTH-04)."""

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import Scope
from app.core.security import TokenError, decode_token
from app.models import User

bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Not signed in or session expired.", headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = decode_token(credentials.credentials, "access")
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, KeyError, ValueError) as exc:
        raise unauthorized from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active or user.role is None or payload.get("ver") != user.token_version:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def has_permission(user: User, *permissions: str) -> bool:
    granted = set(user.role.permissions or []) if user.role else set()
    return any(p in granted for p in permissions)


def require(*permissions: str) -> Callable[[User], User]:
    """Dependency: the user must hold at least one of the given permissions."""

    def checker(user: CurrentUser) -> User:
        if not has_permission(user, *permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
        return user

    return checker


def user_scope(user: User) -> Scope:
    return Scope(user.role.scope) if user.role else Scope.SELF


def allowed_branch_ids(user: User) -> list[uuid.UUID] | None:
    """None means every branch; otherwise the list of branches the user may see."""
    if user_scope(user) == Scope.ALL:
        return None
    return [user.branch_id] if user.branch_id else []


def ensure_branch_access(user: User, branch_id: uuid.UUID) -> None:
    allowed = allowed_branch_ids(user)
    if allowed is not None and branch_id not in allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only access your own branch.")
