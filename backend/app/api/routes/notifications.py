"""Notification centre (ALRT-09): All, Unread, Alerts and Reminders tabs, unread counter, mark as read."""

import time
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require
from app.core.config import settings
from app.core.permissions import P
from app.models import Notification, User
from app.schemas.common import Page
from app.schemas.notifications import MarkedRead, NotificationOut, UnreadCount
from app.services import attendance_service as att
from app.services import audit, jobs
from app.services import notifications as svc

router = APIRouter(prefix="/notifications", tags=["Notifications"])

Tab = Literal["all", "unread", "alerts", "reminders"]
TAB_CATEGORY = {"alerts": "alert", "reminders": "reminder"}


_last_sync: dict = {}  # user id -> when the bell last ran the housekeeping (per server process)


def _sync(db: Session, user: User) -> None:
    """Create reminders that are due and announcement entries. Two polls at the same moment may race: then skip."""
    try:
        svc.sync_for_user(db, user)
        db.commit()
    except IntegrityError:
        db.rollback()


def _tab_filter(query, tab: Tab):
    if tab == "unread":
        return query.where(Notification.read_at.is_(None))
    if tab in TAB_CATEGORY:
        return query.where(Notification.category == TAB_CATEGORY[tab])
    return query


@router.get("", response_model=Page[NotificationOut], summary="My notifications, newest first")
def list_notifications(
    user: CurrentUser,
    db: DbSession,
    tab: Tab = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[NotificationOut]:
    _sync(db, user)
    query = _tab_filter(select(Notification).where(Notification.user_id == user.id), tab)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Notification.created_at.desc(), Notification.id).offset((page - 1) * page_size).limit(page_size))
    return Page(items=[NotificationOut.model_validate(n) for n in rows], total=total, page=page, page_size=page_size)


@router.get("/unread-count", response_model=UnreadCount, summary="Unread counter for the bell icon (poll every 10 s)")
def unread_count(user: CurrentUser, db: DbSession) -> UnreadCount:
    jobs.tick_if_due(db)
    # The bell asks every 10 s. Creating due reminders is many queries, so it runs less often; the count itself is always live.
    if time.monotonic() - _last_sync.get(user.id, -1e9) >= settings.notification_sync_seconds:
        _last_sync[user.id] = time.monotonic()
        _sync(db, user)
    rows = dict(db.execute(
        select(Notification.category, func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None)).group_by(Notification.category)
    ).all())
    return UnreadCount(total=sum(rows.values()), alerts=rows.get("alert", 0), reminders=rows.get("reminder", 0), info=rows.get("info", 0))


@router.post("/{notification_id}/read", response_model=NotificationOut, summary="Mark one as read")
def mark_read(notification_id: uuid.UUID, user: CurrentUser, db: DbSession) -> NotificationOut:
    item = db.get(Notification, notification_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found.")
    if item.read_at is None:
        item.read_at = att.utcnow()
        db.commit()
    return NotificationOut.model_validate(item)


@router.post("/read-all", response_model=MarkedRead, summary="Mark all (or all of one tab) as read")
def mark_all_read(user: CurrentUser, db: DbSession, tab: Tab = "all") -> MarkedRead:
    query = update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if tab in TAB_CATEGORY:
        query = query.where(Notification.category == TAB_CATEGORY[tab])
    result = db.execute(query.values(read_at=att.utcnow()))
    db.commit()
    return MarkedRead(marked=result.rowcount or 0)


@router.post("/run-reminders", summary="Create every reminder that is due now, for everyone (scheduler on the final server)")
def run_reminders(actor: Annotated[User, Depends(require(P.SETTINGS_MANAGE))], request: Request, db: DbSession) -> dict[str, int]:
    result = svc.run_reminders(db)
    audit.record(db, "reminders_run", user=actor, entity="notification", details=result, request=request)
    db.commit()
    return result
