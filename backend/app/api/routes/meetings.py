"""Meetings: a department, a team, a group or one person is invited to a meeting with a pasted video-call link."""

import uuid
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, has_permission, require
from app.core.permissions import P
from app.models import Meeting, MeetingInvitee, User
from app.schemas.meetings import MeetingCreate, MeetingOut, MeetingUpdate, PersonChoice, RespondIn
from app.services import attendance_service as att
from app.services import audit
from app.services import meetings_service as svc

router = APIRouter(prefix="/meetings", tags=["Meetings"])

Viewer = Depends(require(P.MEETINGS_VIEW, P.MEETINGS_CREATE))
Creator = Annotated[User, Depends(require(P.MEETINGS_CREATE))]


def _can_edit(user: User, m: Meeting) -> bool:
    return m.organizer_id == user.id or has_permission(user, P.USERS_MANAGE)


def _by_name(i: MeetingInvitee) -> str:
    return i.user.full_name.lower()


def to_out(user: User, m: Meeting) -> MeetingOut:
    counts = {"accepted": 0, "declined": 0, "pending": 0}
    for i in m.invitees:
        counts[i.response] = counts.get(i.response, 0) + 1
    mine = next((i.response for i in m.invitees if i.user_id == user.id), None)
    visible = m.invitees if (_can_edit(user, m) or len(m.invitees) <= 30) else [i for i in m.invitees if i.user_id == user.id]
    return MeetingOut(
        id=m.id, title=m.title, agenda=m.agenda, kind=m.kind, starts_at=m.starts_at, ends_at=m.starts_at + timedelta(minutes=m.duration_minutes),
        duration_minutes=m.duration_minutes, link=m.link, status=m.status, organizer_id=m.organizer_id, organizer_name=m.organizer.full_name,
        team_name=m.team.name if m.team else None, department_name=m.department.name if m.department else None,
        invitees=[{"user_id": i.user_id, "full_name": i.user.full_name, "response": i.response} for i in sorted(visible, key=_by_name)],
        my_response=mine, can_edit=_can_edit(user, m), counts=counts,
    )


def _get(db: Session, user: User, meeting_id: uuid.UUID) -> Meeting:
    m = db.get(Meeting, meeting_id)
    if m is None or not (m.organizer_id == user.id or any(i.user_id == user.id for i in m.invitees) or has_permission(user, P.USERS_MANAGE)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meeting not found.")
    return m


@router.get("", response_model=list[MeetingOut], dependencies=[Viewer], summary="My meetings: organised by me or I am invited")
def list_meetings(user: CurrentUser, db: DbSession, when: Literal["upcoming", "past", "all"] = "upcoming") -> list[MeetingOut]:
    query = select(Meeting).outerjoin(MeetingInvitee, MeetingInvitee.meeting_id == Meeting.id).where(
        or_(Meeting.organizer_id == user.id, MeetingInvitee.user_id == user.id)
    )
    cutoff = att.utcnow() - timedelta(hours=1)
    if when == "upcoming":
        query = query.where(Meeting.starts_at >= cutoff).order_by(Meeting.starts_at)
    elif when == "past":
        query = query.where(Meeting.starts_at < cutoff).order_by(Meeting.starts_at.desc())
    else:
        query = query.order_by(Meeting.starts_at.desc())
    return [to_out(user, m) for m in db.scalars(query.limit(200)).unique()]


@router.get("/people", response_model=list[PersonChoice], summary="People I may invite to a group or one-to-one meeting")
def people(actor: Creator, db: DbSession, q: str | None = None) -> list[PersonChoice]:
    query = svc.invitable_users(db, actor).order_by(User.full_name).limit(200)
    if q:
        query = query.where(User.full_name.ilike(f"%{q.strip()}%"))
    return [
        PersonChoice(id=u.id, full_name=u.full_name, role_name=u.role.name if u.role else "", branch_name=u.branch.name if u.branch else None)
        for u in db.scalars(query).unique()
    ]


@router.post("", response_model=MeetingOut, status_code=status.HTTP_201_CREATED, summary="Create a meeting and invite people")
def create_meeting(body: MeetingCreate, actor: Creator, request: Request, db: DbSession) -> MeetingOut:
    starts = att.to_utc(body.starts_at)
    if starts < att.utcnow() - timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The meeting time is in the past.")
    invited, extra = svc.resolve_invitees(db, actor, body.kind, body.department_id, body.team_id, body.user_ids)
    meeting = Meeting(
        title=body.title.strip(), agenda=body.agenda, kind=body.kind, starts_at=starts, duration_minutes=body.duration_minutes,
        link=body.link, organizer_id=actor.id, **extra,
    )
    meeting.invitees = [MeetingInvitee(user_id=u.id) for u in invited]
    db.add(meeting)
    db.flush()
    db.refresh(meeting)
    svc.announce(db, meeting, invited, headline=f"{actor.full_name} invited you to a meeting")
    details = {"kind": body.kind, "invited": len(invited)}
    audit.record(db, "meeting_created", user=actor, entity="meeting", entity_id=meeting.id, details=details, request=request)
    db.commit()
    db.refresh(meeting)
    return to_out(actor, meeting)


@router.get("/{meeting_id}", response_model=MeetingOut, dependencies=[Viewer], summary="One meeting")
def get_meeting(meeting_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MeetingOut:
    return to_out(user, _get(db, user, meeting_id))


@router.patch("/{meeting_id}", response_model=MeetingOut, summary="Change, move or cancel a meeting (organizer)")
def update_meeting(meeting_id: uuid.UUID, body: MeetingUpdate, user: CurrentUser, request: Request, db: DbSession) -> MeetingOut:
    meeting = _get(db, user, meeting_id)
    if not _can_edit(user, meeting):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the organizer can change this meeting.")
    changes = body.model_dump(exclude_unset=True)
    moved = False
    if changes.get("title"):
        meeting.title = changes["title"].strip()
    for field in ("agenda", "link"):
        if field in changes:
            setattr(meeting, field, changes[field])
    if changes.get("duration_minutes") and changes["duration_minutes"] != meeting.duration_minutes:
        meeting.duration_minutes = changes["duration_minutes"]
        moved = True
    if changes.get("starts_at") is not None:
        starts = att.to_utc(changes["starts_at"])
        if starts < att.utcnow() - timedelta(minutes=5):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The meeting time is in the past.")
        moved = moved or starts != meeting.starts_at
        meeting.starts_at = starts
    people = [i.user for i in meeting.invitees]
    if changes.get("cancelled") is True and meeting.status != "cancelled":
        meeting.status = "cancelled"
        svc.announce(db, meeting, people, headline="A meeting was cancelled")
    elif changes.get("cancelled") is False and meeting.status == "cancelled":
        meeting.status = "active"
        moved = True
    if moved and meeting.status == "active":
        for i in meeting.invitees:
            i.response = "pending"
        svc.announce(db, meeting, people, headline="A meeting was changed. Please answer again")
    audit.record(db, "meeting_updated", user=user, entity="meeting", entity_id=meeting.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(meeting)
    return to_out(user, meeting)


@router.post("/{meeting_id}/respond", response_model=MeetingOut, dependencies=[Viewer], summary="Accept or decline an invitation")
def respond(meeting_id: uuid.UUID, body: RespondIn, user: CurrentUser, db: DbSession) -> MeetingOut:
    meeting = _get(db, user, meeting_id)
    mine = next((i for i in meeting.invitees if i.user_id == user.id), None)
    if mine is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You are the organizer, so there is nothing to answer.")
    if meeting.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "This meeting was cancelled.")
    mine.response = body.response
    db.commit()
    db.refresh(meeting)
    return to_out(user, meeting)
