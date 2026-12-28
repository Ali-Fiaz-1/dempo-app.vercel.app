"""Recognition: managers praise good work; the person sees it on their dashboard and colleagues of the branch on the wall."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, has_permission, require
from app.api.scope import employee_in_scope, scoped_employees
from app.core.permissions import P
from app.models import Employee, Recognition, User
from app.schemas.common import UtcDatetime
from app.services import audit
from app.services import notifications as notes

router = APIRouter(prefix="/recognitions", tags=["Recognition"])

Giver = Annotated[User, Depends(require(P.RECOGNITION_GIVE))]
BADGES = {"great_work": "Great work", "team_player": "Team player", "helpful": "Helpful", "on_time": "Always on time", "customer": "Happy customer"}


class RecognitionIn(BaseModel):
    employee_id: uuid.UUID
    badge: Literal["great_work", "team_player", "helpful", "on_time", "customer"]
    message: str = Field(min_length=3, max_length=300)

    @field_validator("message")
    @classmethod
    def _trimmed(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Write a few words about what was good.")
        return value


class RecognitionOut(BaseModel):
    id: uuid.UUID
    badge: str
    badge_name: str
    message: str
    employee_name: str
    branch_name: str
    from_name: str
    mine: bool  # I received it
    can_delete: bool
    created_at: UtcDatetime


class Person(BaseModel):
    id: uuid.UUID
    full_name: str
    branch_name: str


def _out(user: User, r: Recognition) -> RecognitionOut:
    return RecognitionOut(
        id=r.id, badge=r.badge, badge_name=BADGES.get(r.badge, r.badge), message=r.message, employee_name=r.employee.full_name,
        branch_name=r.employee.branch.name, from_name=r.from_user.full_name if r.from_user else "Former colleague",
        mine=r.employee.user_id == user.id, can_delete=r.from_user_id == user.id or has_permission(user, P.USERS_MANAGE), created_at=r.created_at,
    )


@router.get("", response_model=list[RecognitionOut], summary="The wall: my branch (everyone for company-wide roles), newest first")
def wall(user: CurrentUser, db: DbSession, mine: bool = False) -> list[RecognitionOut]:
    query = select(Recognition).join(Employee, Employee.id == Recognition.employee_id)
    allowed = allowed_branch_ids(user)
    if mine:
        query = query.where(Employee.user_id == user.id)
    elif allowed is not None:
        query = query.where(or_(Employee.branch_id.in_(allowed), Employee.user_id == user.id, Recognition.from_user_id == user.id))
    rows = db.scalars(query.order_by(Recognition.created_at.desc(), Recognition.id).limit(100)).unique()
    return [_out(user, r) for r in rows]


@router.get("/people", response_model=list[Person], summary="People I may recognise")
def people(user: Giver, db: DbSession) -> list[Person]:
    rows = db.scalars(scoped_employees(user).where(Employee.status != "inactive")).unique()
    choices = [Person(id=e.id, full_name=e.full_name, branch_name=e.branch.name) for e in rows if e.user_id != user.id]
    return sorted(choices, key=lambda p: p.full_name.lower())


@router.post("", response_model=RecognitionOut, status_code=status.HTTP_201_CREATED, summary="Recognise a person's good work")
def give(body: RecognitionIn, user: Giver, request: Request, db: DbSession) -> RecognitionOut:
    employee = employee_in_scope(db, user, body.employee_id)
    if employee.user_id == user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You cannot recognise yourself.")
    item = Recognition(employee_id=employee.id, from_user_id=user.id, badge=body.badge, message=body.message)
    db.add(item)
    db.flush()
    db.refresh(item)
    notes.notify(
        db, employee.user_id, kind="recognition", title=f"{user.full_name} recognised your work: {BADGES[body.badge]}",
        body=body.message, link="/recognition", entity="recognition", entity_id=item.id,
    )
    audit.record(db, "recognition_given", user=user, entity="recognition", entity_id=item.id, details={"badge": body.badge}, request=request)
    db.commit()
    db.refresh(item)
    return _out(user, item)


@router.delete("/{recognition_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a recognition (the giver or Super Admin)")
def remove(recognition_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> None:
    item = db.get(Recognition, recognition_id)
    if item is None or not (item.from_user_id == user.id or has_permission(user, P.USERS_MANAGE)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recognition not found.")
    audit.record(db, "recognition_removed", user=user, entity="recognition", entity_id=item.id, request=request)
    db.delete(item)
    db.commit()
