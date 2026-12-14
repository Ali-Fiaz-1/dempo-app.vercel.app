"""Shifts per branch (ATND-01). Super Admin and HR manage them; anyone with attendance access can read them."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.core.permissions import P
from app.models import Branch, Employee, Shift, User
from app.schemas.attendance import ShiftCreate, ShiftOut, ShiftUpdate
from app.services import audit

router = APIRouter(prefix="/shifts", tags=["Shifts"])

Reader = Depends(require(P.ATTENDANCE_SETTINGS, P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE, P.ATTENDANCE_SELF))
Manager = Annotated[User, Depends(require(P.ATTENDANCE_SETTINGS))]


def _out(db: Session, shift: Shift) -> ShiftOut:
    out = ShiftOut.model_validate(shift)
    out.employee_count = db.scalar(select(func.count()).select_from(Employee).where(Employee.shift_id == shift.id)) or 0
    return out


def _get(db: Session, shift_id: uuid.UUID) -> Shift:
    shift = db.get(Shift, shift_id)
    if shift is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shift not found.")
    return shift


@router.get("", response_model=list[ShiftOut], dependencies=[Reader], summary="List shifts")
def list_shifts(user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None) -> list[ShiftOut]:
    query = select(Shift).order_by(Shift.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Shift.branch_id.in_(allowed))
    if branch_id:
        query = query.where(Shift.branch_id == branch_id)
    return [_out(db, s) for s in db.scalars(query)]


@router.post("", response_model=ShiftOut, status_code=status.HTTP_201_CREATED, summary="Create a shift")
def create_shift(body: ShiftCreate, actor: Manager, request: Request, db: DbSession) -> ShiftOut:
    if db.get(Branch, body.branch_id) is None:
        raise HTTPException(422, "Branch does not exist.")
    ensure_branch_access(actor, body.branch_id)
    shift = Shift(**body.model_dump())
    db.add(shift)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a shift with that name.") from exc
    audit.record(db, "shift_created", user=actor, entity="shift", entity_id=shift.id, details={"name": shift.name}, request=request)
    db.commit()
    return _out(db, shift)


@router.patch("/{shift_id}", response_model=ShiftOut, summary="Edit a shift")
def update_shift(shift_id: uuid.UUID, body: ShiftUpdate, actor: Manager, request: Request, db: DbSession) -> ShiftOut:
    shift = _get(db, shift_id)
    ensure_branch_access(actor, shift.branch_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(shift, field, value)
    if shift.end_time <= shift.start_time:
        db.rollback()
        raise HTTPException(422, "End time must be after start time (overnight shifts are not supported yet).")
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a shift with that name.") from exc
    audit.record(db, "shift_updated", user=actor, entity="shift", entity_id=shift.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    return _out(db, shift)


@router.delete("/{shift_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a shift nobody uses")
def delete_shift(shift_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    shift = _get(db, shift_id)
    ensure_branch_access(actor, shift.branch_id)
    if db.scalar(select(func.count()).select_from(Employee).where(Employee.shift_id == shift.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Employees are assigned to this shift. Move them to another shift first.")
    audit.record(db, "shift_deleted", user=actor, entity="shift", entity_id=shift.id, details={"name": shift.name}, request=request)
    db.delete(shift)
    db.commit()
