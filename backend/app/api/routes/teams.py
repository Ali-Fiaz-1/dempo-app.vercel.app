"""Teams: a named group of employees with one lead. A Team Lead sees only the people of the teams they lead."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, has_permission, require
from app.core.permissions import P, Scope
from app.models import Branch, Employee, Role, Team, TeamMember, User
from app.schemas.teams import LeadChoice, TeamCreate, TeamMemberOut, TeamOut, TeamPerson, TeamUpdate
from app.services import audit

router = APIRouter(prefix="/teams", tags=["Teams"])

Manager = Annotated[User, Depends(require(P.TEAMS_MANAGE))]
Viewer = Depends(require(P.TEAMS_VIEW, P.TEAMS_MANAGE))


def to_out(team: Team) -> TeamOut:
    members = sorted(team.members, key=lambda m: m.employee.full_name.lower())
    return TeamOut(
        id=team.id, name=team.name, description=team.description, branch_id=team.branch_id, branch_name=team.branch.name,
        lead=TeamPerson(id=team.lead.id, full_name=team.lead.full_name, email=team.lead.email) if team.lead else None,
        is_active=team.is_active, member_count=len(members),
        members=[
            TeamMemberOut(employee_id=m.employee_id, full_name=m.employee.full_name, employee_code=m.employee.employee_code, position=m.employee.position)
            for m in members
        ],
    )


def _get(db: Session, team_id: uuid.UUID) -> Team:
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found.")
    return team


def _check_lead(db: Session, lead_id: uuid.UUID, branch_id: uuid.UUID) -> User:
    lead = db.get(User, lead_id)
    if lead is None or not lead.is_active or lead.role is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose an active user as the team lead.")
    if lead.branch_id != branch_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The team lead must work in the same branch as the team.")
    if lead.role.scope not in (Scope.TEAM, Scope.BRANCH) and lead.role.key != "super_admin":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"{lead.full_name} has the role {lead.role.name}. Ask a Super Admin to give them the Team Lead role first.",
        )
    return lead


def _set_members(db: Session, team: Team, employee_ids: list[uuid.UUID]) -> None:
    wanted = list(dict.fromkeys(employee_ids))
    employees = list(db.scalars(select(Employee).where(Employee.id.in_(wanted)))) if wanted else []
    if len(employees) != len(wanted):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "One of the chosen people does not exist.")
    for employee in employees:
        if employee.branch_id != team.branch_id or employee.status == "inactive":
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"{employee.full_name} is inactive or works in another branch, so cannot join this team."
            )
    keep = set(wanted)
    team.members = [m for m in team.members if m.employee_id in keep]
    present = {m.employee_id for m in team.members}
    for employee in employees:
        if employee.id not in present:
            team.members.append(TeamMember(employee_id=employee.id))


def _can_see(user: User, team: Team) -> bool:
    if has_permission(user, P.TEAMS_MANAGE):
        allowed = allowed_branch_ids(user)
        return allowed is None or team.branch_id in allowed
    return team.lead_user_id == user.id


@router.get("", response_model=list[TeamOut], dependencies=[Viewer], summary="Teams I may see")
def list_teams(
    user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None, include_inactive: Annotated[bool, Query()] = False
) -> list[TeamOut]:
    query = select(Team).order_by(Team.name)
    if has_permission(user, P.TEAMS_MANAGE):
        allowed = allowed_branch_ids(user)
        if allowed is not None:
            query = query.where(Team.branch_id.in_(allowed))
    else:
        query = query.where(Team.lead_user_id == user.id)
    if branch_id:
        query = query.where(Team.branch_id == branch_id)
    if not include_inactive:
        query = query.where(Team.is_active.is_(True))
    return [to_out(t) for t in db.scalars(query).unique()]


@router.get("/lead-choices", response_model=list[LeadChoice], summary="People who can lead a team in this branch")
def lead_choices(actor: Manager, db: DbSession, branch_id: uuid.UUID) -> list[LeadChoice]:
    ensure_branch_access(actor, branch_id)
    rows = db.execute(
        select(User, Role).join(Role, User.role_id == Role.id)
        .where(User.branch_id == branch_id, User.is_active.is_(True), Role.scope.in_([Scope.TEAM.value, Scope.BRANCH.value]))
        .order_by(User.full_name)
    ).all()
    return [LeadChoice(id=u.id, full_name=u.full_name, email=u.email, role_name=r.name) for u, r in rows]


@router.post("", response_model=TeamOut, status_code=status.HTTP_201_CREATED, summary="Create a team")
def create_team(body: TeamCreate, actor: Manager, request: Request, db: DbSession) -> TeamOut:
    ensure_branch_access(actor, body.branch_id)
    if db.get(Branch, body.branch_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found.")
    name = body.name.strip()
    if db.scalar(select(Team.id).where(Team.branch_id == body.branch_id, Team.name == name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a team with that name.")
    if body.lead_user_id:
        _check_lead(db, body.lead_user_id, body.branch_id)
    team = Team(name=name, description=body.description, branch_id=body.branch_id, lead_user_id=body.lead_user_id)
    db.add(team)
    db.flush()
    _set_members(db, team, body.member_ids)
    audit.record(db, "team_created", user=actor, entity="team", entity_id=team.id, details={"name": name}, request=request)
    db.commit()
    db.refresh(team)
    return to_out(team)


@router.get("/{team_id}", response_model=TeamOut, dependencies=[Viewer], summary="One team")
def get_team(team_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TeamOut:
    team = _get(db, team_id)
    if not _can_see(user, team):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found.")
    return to_out(team)


@router.patch("/{team_id}", response_model=TeamOut, summary="Edit a team, change its lead or members, or make it inactive")
def update_team(team_id: uuid.UUID, body: TeamUpdate, actor: Manager, request: Request, db: DbSession) -> TeamOut:
    team = _get(db, team_id)
    if not _can_see(actor, team):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found.")
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"]:
        name = changes["name"].strip()
        if name != team.name and db.scalar(select(Team.id).where(Team.branch_id == team.branch_id, Team.name == name)):
            raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a team with that name.")
        team.name = name
    if "description" in changes:
        team.description = changes["description"]
    if "lead_user_id" in changes:
        if changes["lead_user_id"]:
            _check_lead(db, changes["lead_user_id"], team.branch_id)
        team.lead_user_id = changes["lead_user_id"]
    if changes.get("is_active") is not None:
        team.is_active = changes["is_active"]
    if body.member_ids is not None:
        _set_members(db, team, body.member_ids)
    audit.record(db, "team_updated", user=actor, entity="team", entity_id=team.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(team)
    return to_out(team)
