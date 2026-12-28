"""User accounts (AUTH-01, AUTH-06, AUTH-08). Super Admin manages every role; HR manages Employee accounts."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, has_permission, require
from app.api.routes.employees import next_employee_code
from app.core.permissions import P
from app.models import Branch, Employee, Role, User
from app.schemas.common import Page
from app.schemas.users import UserCreate, UserCreated, UserOut, UserUpdate
from app.services import account_service, audit, mfa_service

router = APIRouter(prefix="/users", tags=["Users"])

EMPLOYEE_ROLE = "employee"
Viewer = Depends(require(P.USERS_VIEW, P.USERS_MANAGE))
Deactivator = Annotated[User, Depends(require(P.USERS_DEACTIVATE, P.USERS_MANAGE))]


def to_out(user: User) -> UserOut:
    out = UserOut.model_validate(user)
    out.has_password = bool(user.password_hash) and not user.activation_pending
    out.mfa_enabled = user.totp_enabled_at is not None
    out.activation_pending = user.activation_pending
    out.employee_id = user.employee.id if user.employee else None
    out.employee_code = user.employee.employee_code if user.employee else None
    return out


def _get(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    return user


def _role(db: Session, key: str) -> Role:
    role = db.scalar(select(Role).where(Role.key == key))
    if role is None:
        raise HTTPException(422, "This role does not exist.")
    return role


def _can_manage(actor: User, target_role_key: str) -> bool:
    """Super Admin manages every role. HR (users.create_employee) manages only Employee accounts."""
    if has_permission(actor, P.USERS_MANAGE):
        return True
    return has_permission(actor, P.USERS_CREATE_EMPLOYEE) and target_role_key == EMPLOYEE_ROLE


def _check_branch(db: Session, role: Role, branch_id: uuid.UUID | None) -> None:
    if branch_id is None:
        if role.key != "super_admin":
            raise HTTPException(422, "A branch is required for this role.")
        return
    if db.get(Branch, branch_id) is None:
        raise HTTPException(422, "Branch does not exist.")


def _link_employee(db: Session, user: User, actor: User, request: Request) -> None:
    """Employee accounts are tied to an employee record: reuse the one with the same email, or create it."""
    employee = db.scalar(select(Employee).where(func.lower(Employee.email) == user.email.lower()))
    if employee is None:
        employee = Employee(
            employee_code=next_employee_code(db), full_name=user.full_name, email=user.email, phone=user.phone,
            branch_id=user.branch_id, status="active",
        )
        db.add(employee)
        audit.record(
            db, "employee_created", user=actor, entity="employee", details={"via": "user_account", "name": user.full_name}, request=request
        )
    elif employee.user_id is not None and employee.user_id != user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This employee already has an account.")
    employee.user_id = user.id
    db.flush()


@router.get("", response_model=Page[UserOut], dependencies=[Viewer], summary="List user accounts")
def list_users(
    db: DbSession,
    search: Annotated[str | None, Query(description="Name or email")] = None,
    role_key: str | None = None,
    branch_id: uuid.UUID | None = None,
    active: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[UserOut]:
    query = select(User)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(or_(User.full_name.ilike(like), User.email.ilike(like)))
    if role_key:
        query = query.join(Role, User.role_id == Role.id).where(Role.key == role_key)
    if branch_id:
        query = query.where(User.branch_id == branch_id)
    if active is not None:
        query = query.where(User.is_active.is_(active))
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(User.full_name).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[to_out(u) for u in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=UserCreated, status_code=status.HTTP_201_CREATED, summary="Create an account (AUTH-01)")
def create_user(body: UserCreate, actor: CurrentUser, request: Request, db: DbSession) -> UserCreated:
    if not has_permission(actor, P.USERS_MANAGE, P.USERS_CREATE_EMPLOYEE):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
    if not _can_manage(actor, body.role_key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only create Employee accounts.")
    role = _role(db, body.role_key)
    _check_branch(db, role, body.branch_id)

    address = body.email.lower()
    if db.scalar(select(User.id).where(User.email == address)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    user = User(email=address, full_name=body.full_name, phone=body.phone, role_id=role.id, branch_id=body.branch_id, is_active=True)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from exc
    db.refresh(user)
    if role.key == EMPLOYEE_ROLE:
        _link_employee(db, user, actor, request)
    audit.record(
        db, "user_created", user=actor, entity="user", entity_id=user.id, details={"email": address, "role": role.key}, request=request
    )
    sent, generated = account_service.invite(db, user, temporary_password=body.initial_password or None)
    db.commit()
    db.refresh(user)
    return UserCreated(**to_out(user).model_dump(), email_sent=sent, temporary_password=generated)


@router.get("/{user_id}", response_model=UserOut, dependencies=[Viewer], summary="One account")
def get_user(user_id: uuid.UUID, db: DbSession) -> UserOut:
    return to_out(_get(db, user_id))


@router.patch("/{user_id}", response_model=UserOut, summary="Edit an account: name, email, phone, branch, role")
def update_user(user_id: uuid.UUID, body: UserUpdate, actor: CurrentUser, request: Request, db: DbSession) -> UserOut:
    user = _get(db, user_id)
    changes = body.model_dump(exclude_unset=True)
    if not _can_manage(actor, user.role.key if user.role else ""):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to edit this account.")

    if "role_key" in changes and changes["role_key"] != (user.role.key if user.role else None):
        if not has_permission(actor, P.USERS_MANAGE):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a Super Admin can change roles.")
        if user.id == actor.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "You cannot change your own role.")
        account_service.ensure_not_last_super_admin(db, user, "change the role of")
        old_role = user.role.key if user.role else None
        role = _role(db, changes["role_key"])
        user.role_id = role.id
        db.flush()
        db.refresh(user)
        account_service.revoke_sessions(db, user)  # the new permissions apply at the next sign-in
        audit.record(
            db, "user_role_changed", user=actor, entity="user", entity_id=user.id,
            details={"from": old_role, "to": role.key}, request=request,
        )
    changes.pop("role_key", None)

    if "branch_id" in changes:
        _check_branch(db, user.role, changes["branch_id"])
    if "email" in changes and changes["email"]:
        changes["email"] = changes["email"].lower()
        if db.scalar(select(User.id).where(User.email == changes["email"], User.id != user.id)):
            raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")

    for field, value in changes.items():
        setattr(user, field, value)
    if user.employee:  # keep the linked employee record in step
        for field in ("full_name", "email", "phone"):
            if field in changes:
                setattr(user.employee, field, changes[field])
    audit.record(db, "user_updated", user=actor, entity="user", entity_id=user.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(user)
    return to_out(user)


def _set_active(user_id: uuid.UUID, active: bool, actor: User, request: Request, db: Session) -> UserOut:
    user = _get(db, user_id)
    if not _can_manage(actor, user.role.key if user.role else ""):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only change Employee accounts.")
    if user.id == actor.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot deactivate or reactivate your own account.")
    if not active:
        account_service.ensure_not_last_super_admin(db, user, "deactivate")
    user.is_active = active
    if not active:
        account_service.revoke_sessions(db, user)  # AUTH-08: signed out everywhere at once
    audit.record(db, "user_activated" if active else "user_deactivated", user=actor, entity="user", entity_id=user.id, request=request)
    db.commit()
    db.refresh(user)
    return to_out(user)


@router.post("/{user_id}/deactivate", response_model=UserOut, summary="Deactivate an account (AUTH-08)")
def deactivate_user(user_id: uuid.UUID, actor: Deactivator, request: Request, db: DbSession) -> UserOut:
    return _set_active(user_id, False, actor, request, db)


@router.post("/{user_id}/activate", response_model=UserOut, summary="Reactivate an account (AUTH-08)")
def activate_user(user_id: uuid.UUID, actor: Deactivator, request: Request, db: DbSession) -> UserOut:
    return _set_active(user_id, True, actor, request, db)


@router.post("/{user_id}/mfa/reset", response_model=UserOut, summary="Turn off someone's two-step sign-in (lost phone)")
def reset_mfa(user_id: uuid.UUID, actor: Annotated[User, Depends(require(P.USERS_MANAGE))], request: Request, db: DbSession) -> UserOut:
    user = _get(db, user_id)
    if user.id == actor.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Use your recovery codes or Turn off in your profile for your own account.")
    mfa_service.admin_reset(db, actor, user, request)
    account_service.revoke_sessions(db, user)
    db.commit()
    db.refresh(user)
    return to_out(user)


@router.post("/{user_id}/resend-setup", response_model=UserCreated, summary="Send a new activation link (or set-password link)")
def resend_setup(
    user_id: uuid.UUID, actor: CurrentUser, request: Request, db: DbSession, new_temporary_password: bool = False
) -> UserCreated:
    user = _get(db, user_id)
    if not _can_manage(actor, user.role.key if user.role else ""):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
    if not user.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This account is deactivated.")
    generated: str | None = None
    if user.activation_pending:
        sent, generated = account_service.invite(db, user, new_temporary_password=new_temporary_password)
    else:
        sent = account_service.send_set_password(db, user)
    audit.record(db, "setup_email_resent", user=actor, entity="user", entity_id=user.id, request=request)
    db.commit()
    return UserCreated(**to_out(user).model_dump(), email_sent=sent, temporary_password=generated)
