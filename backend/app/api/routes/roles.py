"""Roles and their permission checkboxes (AUTH-10). Only the Super Admin changes them."""

import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import DbSession, require
from app.core.permissions import ALL_PERMISSIONS, P
from app.models import Role, User
from app.schemas.roles import PermissionGroup, RoleCreate, RoleDetail, RoleUpdate
from app.services import audit

router = APIRouter(prefix="/roles", tags=["Roles"])

SUPER_ADMIN = "super_admin"
Reader = Depends(require(P.USERS_MANAGE, P.USERS_CREATE_EMPLOYEE, P.USERS_VIEW, P.SETTINGS_MANAGE))
Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]


def _detail(db: Session, role: Role) -> RoleDetail:
    out = RoleDetail.model_validate(role)
    out.user_count = db.scalar(select(func.count()).select_from(User).where(User.role_id == role.id)) or 0
    return out


def _get(db: Session, role_id: uuid.UUID) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found.")
    return role


def _clean_permissions(values: list[str]) -> list[str]:
    unknown = sorted(set(values) - set(ALL_PERMISSIONS))
    if unknown:
        raise HTTPException(422, f"Unknown permission: {', '.join(unknown)}")
    return sorted(set(values))


def _new_key(db: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "role"
    key, n = base, 1
    while db.scalar(select(Role.id).where(Role.key == key)):
        n += 1
        key = f"{base}_{n}"
    return key


def _apply_to_signed_in_users(db: Session, role: Role) -> None:
    """The changed permissions reach each user at their next sign-in or token refresh."""
    db.execute(update(User).where(User.role_id == role.id).values(token_version=User.token_version + 1))


@router.get("", response_model=list[RoleDetail], dependencies=[Reader], summary="Roles with their permissions")
def list_roles(db: DbSession) -> list[RoleDetail]:
    return [_detail(db, r) for r in db.scalars(select(Role).order_by(Role.name))]


@router.get("/permissions", response_model=list[PermissionGroup], dependencies=[Reader], summary="Every permission, grouped by area")
def list_permissions() -> list[PermissionGroup]:
    groups: dict[str, list[str]] = {}
    for key in ALL_PERMISSIONS:
        groups.setdefault(key.split(".")[0], []).append(key)
    return [PermissionGroup(area=area, permissions=keys) for area, keys in groups.items()]


@router.post("", response_model=RoleDetail, status_code=status.HTTP_201_CREATED, summary="Create a custom role")
def create_role(body: RoleCreate, actor: Admin, request: Request, db: DbSession) -> RoleDetail:
    if db.scalar(select(Role.id).where(func.lower(Role.name) == body.name.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "A role with this name already exists.")
    role = Role(
        key=_new_key(db, body.name), name=body.name, description=body.description, scope=body.scope,
        permissions=_clean_permissions(body.permissions), is_system=False,
    )
    db.add(role)
    db.flush()
    audit.record(db, "role_created", user=actor, entity="role", entity_id=role.id, details={"name": role.name}, request=request)
    db.commit()
    return _detail(db, role)


@router.patch("/{role_id}", response_model=RoleDetail, summary="Change a role's permissions (and name or scope of a custom role)")
def update_role(role_id: uuid.UUID, body: RoleUpdate, actor: Admin, request: Request, db: DbSession) -> RoleDetail:
    role = _get(db, role_id)
    changes = body.model_dump(exclude_unset=True)

    if role.is_system and any(k in changes for k in ("name", "scope")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The name and scope of a built-in role cannot be changed.")
    if role.key == SUPER_ADMIN and "permissions" in changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The Super Admin role always has every permission.")
    if "name" in changes and db.scalar(select(Role.id).where(func.lower(Role.name) == changes["name"].lower(), Role.id != role.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A role with this name already exists.")
    if "permissions" in changes:
        changes["permissions"] = _clean_permissions(changes["permissions"] or [])

    changed_access = ("permissions" in changes and changes["permissions"] != sorted(role.permissions or [])) or (
        "scope" in changes and changes["scope"] != role.scope
    )
    for field, value in changes.items():
        setattr(role, field, value)
    if changed_access:
        _apply_to_signed_in_users(db, role)
    audit.record(db, "role_updated", user=actor, entity="role", entity_id=role.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(role)
    return _detail(db, role)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a custom role that nobody uses")
def delete_role(role_id: uuid.UUID, actor: Admin, request: Request, db: DbSession) -> None:
    role = _get(db, role_id)
    if role.is_system:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Built-in roles cannot be deleted.")
    if db.scalar(select(func.count()).select_from(User).where(User.role_id == role.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Move the users of this role to another role first.")
    audit.record(db, "role_deleted", user=actor, entity="role", entity_id=role.id, details={"name": role.name}, request=request)
    db.delete(role)
    db.commit()
