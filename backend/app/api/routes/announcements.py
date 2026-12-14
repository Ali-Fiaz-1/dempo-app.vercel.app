"""Announcements (ANNC-01): Super Admin and HR for anyone, Branch Managers for their own branch."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require, user_scope
from app.core.permissions import P, Scope
from app.models import Announcement, Branch, Role, User
from app.schemas.common import Page
from app.schemas.notifications import AnnouncementIn, AnnouncementOut, AnnouncementUpdate, AuthorRef, NamedRef
from app.services import announcements as svc
from app.services import attendance_service as att
from app.services import audit
from app.services import notifications as notes

router = APIRouter(prefix="/announcements", tags=["Announcements"])

Author = Annotated[User, Depends(require(P.ANNOUNCEMENTS_MANAGE))]
Reader = Depends(require(P.ANNOUNCEMENTS_VIEW, P.ANNOUNCEMENTS_MANAGE))


def to_out(item: Announcement) -> AnnouncementOut:
    return AnnouncementOut(
        id=item.id, title=item.title, body=item.body, audience=item.audience,
        branch=NamedRef(id=item.branch.id, name=item.branch.name) if item.branch else None,
        role=NamedRef(id=item.role.id, name=item.role.name) if item.role else None,
        expires_at=item.expires_at, status=svc.state(item),
        created_by=AuthorRef(id=item.created_by.id, full_name=item.created_by.full_name) if item.created_by else None,
        created_at=item.created_at, updated_at=item.updated_at, withdrawn_at=item.withdrawn_at,
    )


def _check_audience(db: Session, actor: User, audience: str, branch_id, role_id) -> tuple:
    """Returns the (branch_id, role_id) to store. A Branch Manager can only address their own branch."""
    if audience == "all":
        branch_id = role_id = None
    elif audience == "branch":
        role_id = None
        if branch_id is None:
            raise HTTPException(422, "Choose the branch for a branch announcement.")
    elif role_id is None:
        raise HTTPException(422, "Choose the role for a role announcement.")
    if branch_id is not None and db.get(Branch, branch_id) is None:
        raise HTTPException(422, "Branch not found.")
    if role_id is not None and db.get(Role, role_id) is None:
        raise HTTPException(422, "Role not found.")
    if user_scope(actor) != Scope.ALL:
        if audience == "all":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "A Branch Manager can only address their own branch.")
        if branch_id is None and audience == "role":
            branch_id = actor.branch_id
        if branch_id != actor.branch_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "A Branch Manager can only address their own branch.")
    return branch_id, role_id


def _expiry(value):
    if value is None:
        return None
    expires = att.to_utc(value)
    if expires <= att.utcnow():
        raise HTTPException(422, "The expiry must be in the future.")
    return expires


def _get_managed(db: Session, actor: User, announcement_id: uuid.UUID) -> Announcement:
    item = db.get(Announcement, announcement_id)
    if item is None or not svc.can_manage(actor, item):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Announcement not found.")
    return item


@router.get("", response_model=list[AnnouncementOut], dependencies=[Reader], summary="Announcements for me (active, not expired)")
def my_announcements(user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[AnnouncementOut]:
    rows = db.scalars(svc.visible_to(user).order_by(Announcement.created_at.desc()).limit(limit)).unique()
    return [to_out(a) for a in rows]


@router.get("/manage", response_model=Page[AnnouncementOut], summary="Announcements I can edit, including withdrawn and expired")
def manage_list(
    actor: Author, db: DbSession, page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 25
) -> Page[AnnouncementOut]:
    query = svc.manageable(actor)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Announcement.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[to_out(a) for a in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED, summary="Publish an announcement")
def create(body: AnnouncementIn, actor: Author, request: Request, db: DbSession) -> AnnouncementOut:
    branch_id, role_id = _check_audience(db, actor, body.audience, body.branch_id, body.role_id)
    item = Announcement(
        title=body.title.strip(), body=body.body.strip(), audience=body.audience, branch_id=branch_id, role_id=role_id,
        expires_at=_expiry(body.expires_at), status="active", created_by_id=actor.id,
    )
    db.add(item)
    db.flush()
    audit.record(db, "announcement_created", user=actor, entity="announcement", entity_id=item.id, details={"audience": body.audience}, request=request)
    db.commit()
    db.refresh(item)
    return to_out(item)


@router.patch("/{announcement_id}", response_model=AnnouncementOut, summary="Edit an announcement")
def edit(announcement_id: uuid.UUID, body: AnnouncementUpdate, actor: Author, request: Request, db: DbSession) -> AnnouncementOut:
    item = _get_managed(db, actor, announcement_id)
    if item.status == "withdrawn":
        raise HTTPException(status.HTTP_409_CONFLICT, "A withdrawn announcement cannot be edited.")
    changes = body.model_dump(exclude_unset=True)
    if {"audience", "branch_id", "role_id"} & changes.keys():
        audience = changes.get("audience") or item.audience
        branch_id = changes["branch_id"] if "branch_id" in changes else item.branch_id
        role_id = changes["role_id"] if "role_id" in changes else item.role_id
        item.branch_id, item.role_id = _check_audience(db, actor, audience, branch_id, role_id)
        item.audience = audience
    if changes.get("title"):
        item.title = changes["title"].strip()
    if changes.get("body"):
        item.body = changes["body"].strip()
    if "expires_at" in changes:
        item.expires_at = _expiry(changes["expires_at"])
    notes.remove_announcement(db, item)  # entries are re-created with the new text and audience
    audit.record(db, "announcement_updated", user=actor, entity="announcement", entity_id=item.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(item)
    return to_out(item)


@router.post("/{announcement_id}/withdraw", response_model=AnnouncementOut, summary="Withdraw: it disappears for everyone")
def withdraw(announcement_id: uuid.UUID, actor: Author, request: Request, db: DbSession) -> AnnouncementOut:
    item = _get_managed(db, actor, announcement_id)
    if item.status != "withdrawn":
        item.status, item.withdrawn_at = "withdrawn", att.utcnow()
        notes.remove_announcement(db, item)
        audit.record(db, "announcement_withdrawn", user=actor, entity="announcement", entity_id=item.id, request=request)
        db.commit()
        db.refresh(item)
    return to_out(item)
