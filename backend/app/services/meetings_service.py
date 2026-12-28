"""Meetings: who a person may invite, the invitations, and the reminder 15 minutes before."""

import uuid
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import allowed_branch_ids, has_permission, user_scope
from app.api.scope import led_team_member_ids
from app.core.permissions import P, Scope
from app.models import Department, Employee, Meeting, MeetingInvitee, Team, TeamMember, User
from app.services import attendance_service as att
from app.services import email

REMINDER_MINUTES = 15
MAX_INVITEES = 300


def invitable_users(db: Session, actor: User):
    """The accounts this person may invite to a group or one-to-one meeting."""
    query = select(User).where(User.is_active.is_(True), User.id != actor.id, User.activation_pending.is_(False))
    scope = user_scope(actor)
    if scope == Scope.ALL:
        return query
    if scope == Scope.BRANCH:
        return query.where(User.branch_id == actor.branch_id)
    if scope == Scope.TEAM:
        mine = select(Employee.user_id).where(Employee.id.in_(led_team_member_ids(actor)), Employee.user_id.is_not(None))
        return query.where(User.id.in_(mine))
    return query.where(User.id.is_(None))  # employees cannot create meetings


def _users_of_employees(db: Session, employee_filter) -> list[User]:
    ids = [i for i in db.scalars(select(Employee.user_id).where(employee_filter, Employee.status != "inactive", Employee.user_id.is_not(None)))]
    return list(db.scalars(select(User).where(User.id.in_(ids), User.is_active.is_(True))).unique()) if ids else []


def resolve_invitees(db: Session, actor: User, kind: str, department_id, team_id, user_ids: list[uuid.UUID]) -> tuple[list[User], dict]:
    """Returns (people to invite, extra fields for the meeting row). Raises 403/422 when the choice is outside the person's reach."""
    extra: dict = {"branch_id": actor.branch_id}
    if kind == "department":
        department = db.get(Department, department_id) if department_id else None
        if department is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose the department.")
        allowed = allowed_branch_ids(actor)
        if user_scope(actor) == Scope.TEAM or (allowed is not None and department.branch_id not in allowed):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only call meetings for your own branch's departments.")
        people = _users_of_employees(db, Employee.department_id == department.id)
        extra.update(department_id=department.id, branch_id=department.branch_id)
    elif kind == "team":
        team = db.get(Team, team_id) if team_id else None
        if team is None or not team.is_active:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose an active team.")
        allowed = allowed_branch_ids(actor)
        leads_it = team.lead_user_id == actor.id
        if not leads_it and (not has_permission(actor, P.TEAMS_MANAGE) or (allowed is not None and team.branch_id not in allowed)):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only call meetings for teams you lead or manage.")
        member_ids = select(TeamMember.employee_id).where(TeamMember.team_id == team.id)
        people = _users_of_employees(db, Employee.id.in_(member_ids))
        if team.lead is not None and team.lead.is_active:
            people.append(team.lead)
        extra.update(team_id=team.id, branch_id=team.branch_id)
    else:
        wanted = list(dict.fromkeys(user_ids))
        if kind == "one_to_one" and len(wanted) != 1:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose exactly one person for a one-to-one meeting.")
        if kind == "group" and len(wanted) < 2:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose at least two people for a group meeting.")
        people = list(db.scalars(invitable_users(db, actor).where(User.id.in_(wanted))).unique())
        if len(people) != len(wanted):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot invite one of the chosen people.")
    unique = {u.id: u for u in people if u.id != actor.id}
    if not unique:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nobody with an account was found to invite.")
    if len(unique) > MAX_INVITEES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"At most {MAX_INVITEES} people can be invited.")
    return list(unique.values()), extra


def when_text(meeting: Meeting) -> str:
    local = att.to_local(meeting.starts_at)
    return local.strftime("%a %d %b %Y, %I:%M %p").replace(" 0", " ")


def announce(db: Session, meeting: Meeting, people: list[User], *, headline: str) -> None:
    """In-app notification (and an e-mail) for each person. E-mail problems never stop the meeting from being saved."""
    from app.services import notifications as notes

    body = f"{meeting.title} · {when_text(meeting)} · {meeting.duration_minutes} min"
    for person in people:
        notes.notify(db, person.id, kind="meeting", category="reminder", title=headline, body=body, link="/meetings", entity="meeting", entity_id=meeting.id)
        try:
            email.send_email(
                person.email, f"{headline}: {meeting.title}",
                f"Hello {person.full_name},\n\n{headline}\n\n{meeting.title}\nWhen: {when_text(meeting)} ({meeting.duration_minutes} minutes)\n"
                f"Organizer: {meeting.organizer.full_name}\n" + (f"Join: {meeting.link}\n" if meeting.link else "")
                + (f"\nAgenda:\n{meeting.agenda}\n" if meeting.agenda else "") + "\nAccept or decline in DEMPO > Meetings.",
            )
        except Exception:  # noqa: BLE001
            pass


def remind(db: Session, user: User) -> None:
    """15 minutes before a meeting starts, remind the organizer and everyone who has not declined (once)."""
    from app.services import notifications as notes

    now = att.utcnow()
    horizon = now + timedelta(minutes=REMINDER_MINUTES)
    rows = db.scalars(
        select(Meeting).outerjoin(MeetingInvitee, MeetingInvitee.meeting_id == Meeting.id)
        .where(Meeting.status == "active", Meeting.starts_at > now - timedelta(minutes=5), Meeting.starts_at <= horizon)
        .where((Meeting.organizer_id == user.id) | ((MeetingInvitee.user_id == user.id) & (MeetingInvitee.response != "declined")))
    ).unique()
    for meeting in rows:
        notes.notify(
            db, user.id, kind="meeting_soon", category="reminder", title="A meeting starts soon",
            body=f"{meeting.title} · {when_text(meeting)}" + (" · open Meetings to join" if meeting.link else ""), link="/meetings",
            entity="meeting", entity_id=meeting.id, dedupe_key=f"meeting-soon:{meeting.id}",
        )
