"""Holiday list per branch and year (ATND-08). A holiday never counts as absence and never lowers a score."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import extract, or_, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.core.permissions import P
from app.models import Branch, Holiday, User
from app.schemas.attendance import HolidayCreate, HolidayOut
from app.services import audit

router = APIRouter(prefix="/holidays", tags=["Holidays"])

Reader = Depends(require(P.ATTENDANCE_SETTINGS, P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE, P.ATTENDANCE_SELF))
Manager = Annotated[User, Depends(require(P.ATTENDANCE_SETTINGS))]


@router.get("", response_model=list[HolidayOut], dependencies=[Reader], summary="Holidays of a year (default: this year)")
def list_holidays(
    user: CurrentUser,
    db: DbSession,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    branch_id: uuid.UUID | None = None,
) -> list[HolidayOut]:
    query = select(Holiday).where(extract("year", Holiday.holiday_date) == (year or date.today().year)).order_by(Holiday.holiday_date)
    allowed = allowed_branch_ids(user)
    if allowed is not None:  # branch-limited users see their branch's holidays and the company-wide ones
        query = query.where(or_(Holiday.branch_id.is_(None), Holiday.branch_id.in_(allowed)))
    if branch_id:
        query = query.where(or_(Holiday.branch_id.is_(None), Holiday.branch_id == branch_id))
    return [HolidayOut.model_validate(h) for h in db.scalars(query)]


@router.post("", response_model=HolidayOut, status_code=status.HTTP_201_CREATED, summary="Add a holiday")
def create_holiday(body: HolidayCreate, actor: Manager, request: Request, db: DbSession) -> HolidayOut:
    if body.branch_id is not None:
        if db.get(Branch, body.branch_id) is None:
            raise HTTPException(422, "Branch does not exist.")
        ensure_branch_access(actor, body.branch_id)
    same = select(Holiday.id).where(Holiday.holiday_date == body.holiday_date)
    same = same.where(Holiday.branch_id.is_(None) if body.branch_id is None else Holiday.branch_id == body.branch_id)
    if db.scalar(same):
        raise HTTPException(status.HTTP_409_CONFLICT, "There is already a holiday on this date.")
    holiday = Holiday(**body.model_dump())
    db.add(holiday)
    db.flush()
    audit.record(
        db, "holiday_created", user=actor, entity="holiday", entity_id=holiday.id,
        details={"date": str(holiday.holiday_date), "name": holiday.name}, request=request,
    )
    db.commit()
    return HolidayOut.model_validate(holiday)


@router.delete("/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a holiday")
def delete_holiday(holiday_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    holiday = db.get(Holiday, holiday_id)
    if holiday is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Holiday not found.")
    if holiday.branch_id is not None:
        ensure_branch_access(actor, holiday.branch_id)
    audit.record(db, "holiday_deleted", user=actor, entity="holiday", entity_id=holiday.id, details={"name": holiday.name}, request=request)
    db.delete(holiday)
    db.commit()
