"""Live screen and webcam viewing (Part 3.4).

A manager asks to watch an employee's screen or webcam. The employee sees a request and must accept; the browser then
asks for screen or camera permission again. The video goes straight between the two browsers (WebRTC). This server only
passes the set-up messages and keeps a log: nothing is recorded, and nothing starts without the employee's click.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, require
from app.api.scope import employee_in_scope
from app.core.config import settings
from app.core.permissions import P
from app.models import Employee, User, ViewSession
from app.schemas.view_session import DeclineIn, IceServer, Signal, SignalIn, ViewHistoryRow, ViewRequest, ViewSessionOut
from app.services import attendance_service as att
from app.services import audit, turn
from app.services import notifications as notes

router = APIRouter(prefix="/view-sessions", tags=["Live screen and webcam viewing"])

Watcher = Annotated[User, Depends(require(P.MONITORING_VIEW))]
OPEN = ("requested", "accepted")
MAX_SIGNALS = 300
MAX_SIGNAL_CHARS = 20_000
LABEL = {"screen": "screen", "webcam": "webcam"}


def ice_servers() -> list[IceServer]:
    return [IceServer(urls=s["urls"] if isinstance(s["urls"], list) else [s["urls"]], username=s.get("username"),
                      credential=s.get("credential")) for s in turn.ice_servers()]


def _seconds(a: datetime, b: datetime) -> float:
    return (a - b).total_seconds()


def _close(session: ViewSession, status_: str, reason: str, now: datetime) -> None:
    session.status, session.ended_reason, session.ended_at = status_, reason, now


def refresh(session: ViewSession, now: datetime) -> None:
    """Close a request nobody answered, or a live view that went quiet."""
    if session.status == "requested" and _seconds(now, session.created_at) > settings.view_request_seconds:
        _close(session, "expired", "expired", now)
    elif session.status == "accepted":
        last = max(t for t in (session.viewer_ping_at, session.target_ping_at, session.accepted_at, session.created_at) if t)
        if _seconds(now, last) > settings.view_lost_seconds:
            _close(session, "ended", "lost", now)


def lock_query(session_id: uuid.UUID):
    return select(ViewSession.id).where(ViewSession.id == session_id).with_for_update()


def _load(db: DbSession, session_id: uuid.UUID, user: User, *, lock: bool = False) -> tuple[ViewSession, str]:
    # lock: both browsers post set-up messages at the same moment; the row lock keeps one from overwriting the other
    if lock:
        # lock the row on its own: Postgres refuses FOR UPDATE on the joined viewer/employee rows
        db.execute(lock_query(session_id))
    session = db.get(ViewSession, session_id, populate_existing=lock)
    if session is None or user.id not in (session.viewer_id, session.target_user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "View not found.")
    refresh(session, att.utcnow())
    return session, "viewer" if user.id == session.viewer_id else "employee"


def _out(session: ViewSession, you: str, now: datetime, after: int = 0) -> ViewSessionOut:
    left = max(0, int(settings.view_request_seconds - _seconds(now, session.created_at))) if session.status == "requested" else None
    open_ = session.status in OPEN
    return ViewSessionOut(
        id=session.id, kind=session.kind, status=session.status, viewer_id=session.viewer_id,
        viewer_name=session.viewer.full_name if session.viewer else None, employee_id=session.employee_id,
        employee_name=session.employee.full_name, employee_code=session.employee.employee_code, created_at=session.created_at,
        accepted_at=session.accepted_at, ended_at=session.ended_at, ended_reason=session.ended_reason, expires_in=left, you_are=you,
        ice_servers=ice_servers() if session.status == "accepted" else [], relay=turn.relay_available(),
        signals=[Signal(**s) for s in (session.signals or []) if s["n"] > after] if open_ else [],
    )


def _ping(session: ViewSession, you: str, now: datetime) -> None:
    if session.status == "accepted":
        if you == "viewer":
            session.viewer_ping_at = now
        else:
            session.target_ping_at = now


@router.post("", response_model=ViewSessionOut, status_code=status.HTTP_201_CREATED,
             summary="Ask to watch an employee's screen or webcam; the employee must accept")
def request_view(body: ViewRequest, user: Watcher, request: Request, db: DbSession) -> ViewSessionOut:
    employee: Employee = employee_in_scope(db, user, body.employee_id)
    target = employee.user
    if target is None or not target.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This employee has no active account to watch.")
    if target.id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot watch yourself.")
    now = att.utcnow()
    for old in db.scalars(select(ViewSession).where(ViewSession.target_user_id == target.id, ViewSession.status.in_(OPEN))):
        refresh(old, now)
        if old.status in OPEN:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{employee.full_name} is already being viewed or has a pending request.")
    session = ViewSession(viewer_id=user.id, target_user_id=target.id, employee_id=employee.id, kind=body.kind, created_at=now, signals=[])
    db.add(session)
    db.flush()
    audit.record(db, "view_requested", user=user, entity="employee", entity_id=employee.id,
                 details={"kind": body.kind, "employee": employee.full_name, "session": str(session.id)}, request=request)
    notes.notify(db, target.id, kind="view_request", category="alert", severity="medium",
                 title=f"{user.full_name} asked to view your {LABEL[body.kind]}",
                 body="Open DEMPO and choose Accept or Decline. Nothing starts until you accept.", entity="view_session", entity_id=session.id)
    db.commit()
    db.refresh(session)
    return _out(session, "viewer", now)


@router.get("/incoming", response_model=list[ViewSessionOut], summary="Requests to me, and views of me that are live (the app asks every few seconds)")
def incoming(user: CurrentUser, db: DbSession) -> list[ViewSessionOut]:
    now = att.utcnow()
    rows = list(db.scalars(select(ViewSession).where(ViewSession.target_user_id == user.id, ViewSession.status.in_(OPEN)).order_by(ViewSession.created_at)))
    for s in rows:
        refresh(s, now)
        _ping(s, "employee", now)
    db.commit()
    return [_out(s, "employee", now) for s in rows if s.status in OPEN]


@router.get("/mine", response_model=list[ViewHistoryRow], summary="Who has asked to view me (the last 30)")
def my_history(user: CurrentUser, db: DbSession) -> list[ViewHistoryRow]:
    rows = db.scalars(select(ViewSession).where(ViewSession.target_user_id == user.id).order_by(ViewSession.created_at.desc()).limit(30))
    out = []
    for s in rows:
        refresh(s, att.utcnow())
        seconds = int(_seconds(s.ended_at, s.accepted_at)) if s.ended_at and s.accepted_at else None
        out.append(ViewHistoryRow(id=s.id, kind=s.kind, status=s.status, viewer_name=s.viewer.full_name if s.viewer else None,
                                  created_at=s.created_at, ended_at=s.ended_at, duration_seconds=seconds))
    db.commit()
    return out


@router.get("/{session_id}", response_model=ViewSessionOut, summary="State of a view, with new set-up messages after number `after`")
def get_view(session_id: uuid.UUID, user: CurrentUser, db: DbSession, after: Annotated[int, Query(ge=0)] = 0) -> ViewSessionOut:
    session, you = _load(db, session_id, user)
    now = att.utcnow()
    _ping(session, you, now)
    db.commit()
    return _out(session, you, now, after)


@router.post("/{session_id}/accept", response_model=ViewSessionOut, summary="The employee agrees; the browser then asks for screen or camera access")
def accept(session_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> ViewSessionOut:
    session, you = _load(db, session_id, user)
    if you != "employee":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the person being viewed can accept.")
    if session.status != "requested":
        raise HTTPException(status.HTTP_409_CONFLICT, "This request is no longer open.")
    now = att.utcnow()
    session.status, session.accepted_at, session.target_ping_at = "accepted", now, now
    audit.record(db, "view_accepted", user=user, entity="employee", entity_id=session.employee_id,
                 details={"kind": session.kind, "viewer": session.viewer.full_name if session.viewer else None, "session": str(session.id)}, request=request)
    db.commit()
    return _out(session, you, now)


@router.post("/{session_id}/decline", response_model=ViewSessionOut,
             summary="The employee says no, or their device cannot share (reason: not_supported, permission_denied)")
def decline(session_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession, body: DeclineIn | None = None) -> ViewSessionOut:
    session, you = _load(db, session_id, user)
    if you != "employee":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the person being viewed can decline.")
    if session.status != "requested":
        raise HTTPException(status.HTTP_409_CONFLICT, "This request is no longer open.")
    now = att.utcnow()
    reason = body.reason if body else "declined"
    _close(session, "declined", reason, now)
    audit.record(db, "view_declined", user=user, entity="employee", entity_id=session.employee_id,
                 details={"kind": session.kind, "reason": reason, "session": str(session.id)}, request=request)
    title = (f"{session.employee.full_name}'s device cannot share the {LABEL[session.kind]}" if reason == "not_supported"
             else f"{session.employee.full_name} declined your {LABEL[session.kind]} view request")
    notes.notify(db, session.viewer_id, kind="view_declined", category="info", title=title, entity="view_session", entity_id=session.id)
    db.commit()
    return _out(session, you, now)


@router.post("/{session_id}/signal", status_code=status.HTTP_204_NO_CONTENT, summary="Pass a WebRTC set-up message to the other side")
def signal(session_id: uuid.UUID, body: SignalIn, user: CurrentUser, db: DbSession) -> None:
    session, you = _load(db, session_id, user, lock=True)
    if session.status != "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, "This view is not live.")
    if (body.type == "offer" and you != "employee") or (body.type == "answer" and you != "viewer"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The employee sends the offer and the viewer sends the answer.")
    if len(str(body.data)) > MAX_SIGNAL_CHARS:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Message too large.")
    signals = list(session.signals or [])
    if len(signals) >= MAX_SIGNALS:
        raise HTTPException(status.HTTP_409_CONFLICT, "Too many set-up messages.")
    signals.append({"n": len(signals) + 1, "sender": you, "type": body.type, "data": body.data})
    session.signals = signals  # a new list, so the JSON column notices the change
    _ping(session, you, att.utcnow())
    db.commit()


@router.post("/{session_id}/end", response_model=ViewSessionOut, summary="Stop (either side). Always works, for the employee too")
def end(session_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> ViewSessionOut:
    session, you = _load(db, session_id, user)
    now = att.utcnow()
    if session.status in OPEN:
        was_live = session.status == "accepted"
        _close(session, "ended", you, now)
        if was_live:
            audit.record(db, "view_ended", user=user, entity="employee", entity_id=session.employee_id,
                         details={"kind": session.kind, "ended_by": you, "session": str(session.id),
                                  "seconds": int(_seconds(now, session.accepted_at)) if session.accepted_at else None}, request=request)
        else:  # the viewer withdrew a request nobody had answered
            _close(session, "ended", "viewer", now)
        db.commit()
    return _out(session, you, now)
