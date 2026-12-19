"""The shift roster: who works which shift on which day, and shift swaps between colleagues.

A day without an entry follows the employee's usual shift and the branch's weekly offs. An entry replaces both for that day
(a shift = work that shift, no shift = rest day). Managers and HR plan from today on; the past is never rewritten.
"""

import uuid
from datetime import date, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require, user_scope
from app.api.scope import employee_in_scope, scoped_employees
from app.core.permissions import P, Scope
from app.core.timeutil import utcnow
from app.models import Employee, RosterEntry, Shift, SwapRequest, User
from app.schemas.common import ORMModel, UtcDatetime
from app.services import alerts, audit
from app.services import attendance_service as att
from app.services import notifications as notes

router = APIRouter(prefix="/roster", tags=["Roster"])

Planner = Annotated[User, Depends(require(P.ATTENDANCE_MANAGE))]
EmployeeUser = Annotated[User, Depends(require(P.ATTENDANCE_SELF))]
Approver = Annotated[User, Depends(require(P.ATTENDANCE_APPROVE))]
AnyAttendance = Depends(require(P.ATTENDANCE_MANAGE, P.ATTENDANCE_SELF, P.ATTENDANCE_APPROVE))
MAX_DAYS = 31


class ShiftBrief(ORMModel):
    id: uuid.UUID
    name: str
    start_time: time
    end_time: time


class RosterDay(BaseModel):
    date: date
    source: Literal["roster", "usual"]
    works: bool
    shift: ShiftBrief | None


class RosterRow(BaseModel):
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    branch_id: uuid.UUID
    branch_name: str
    days: list[RosterDay]


class RosterOut(BaseModel):
    start: date
    end: date
    rows: list[RosterRow]


class RosterSet(BaseModel):
    employee_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    dates: list[date] = Field(min_length=1, max_length=MAX_DAYS)
    shift_id: uuid.UUID | None = None  # empty = rest day
    clear: bool = False  # true = go back to the usual shift


class SwapCreate(BaseModel):
    partner_id: uuid.UUID
    work_date: date
    reason: str | None = Field(default=None, max_length=300)


class SwapAnswer(BaseModel):
    accept: bool


class SwapDecision(BaseModel):
    comment: str | None = Field(default=None, max_length=300)


class EmployeeRef(ORMModel):
    id: uuid.UUID
    employee_code: str
    full_name: str


class PersonRef(ORMModel):
    id: uuid.UUID
    full_name: str


class SwapOut(ORMModel):
    id: uuid.UUID
    requester: EmployeeRef
    partner: EmployeeRef
    work_date: date
    reason: str | None
    status: Literal["pending_partner", "pending_manager", "approved", "rejected", "cancelled"]
    decided_by: PersonRef | None
    decision_comment: str | None
    created_at: UtcDatetime


# ---------------------------------------------------------------- the plan


def _brief(shift: Shift | None) -> ShiftBrief | None:
    return ShiftBrief.model_validate(shift) if shift else None


def _day(employee: Employee, day: date) -> RosterDay:
    shift = att.shift_on(employee, day)
    roster = att._roster(att.object_session(employee), day)  # noqa: SLF001 - same module family, read only
    return RosterDay(date=day, source="roster" if employee.id in roster else "usual", works=att.works_on(employee, day), shift=_brief(shift))


@router.get("", response_model=RosterOut, dependencies=[AnyAttendance], summary="The plan of the people I can see, for up to 31 days")
def get_roster(user: CurrentUser, db: DbSession, start: date, end: date, branch_id: uuid.UUID | None = None) -> RosterOut:
    if end < start or (end - start).days >= MAX_DAYS:
        raise HTTPException(422, f"Choose at most {MAX_DAYS} days.")
    query = scoped_employees(user).where(Employee.status != "inactive").order_by(Employee.full_name)
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    rows = []
    for e in db.scalars(query).unique():
        days = [_day(e, start + timedelta(days=i)) for i in range((end - start).days + 1)]
        rows.append(
            RosterRow(employee_id=e.id, employee_code=e.employee_code, employee_name=e.full_name, branch_id=e.branch_id, branch_name=e.branch.name, days=days)
        )
    return RosterOut(start=start, end=end, rows=rows)


@router.put("", response_model=RosterOut, summary="Plan: set a shift (or a rest day) for people on days, or go back to the usual shift")
def set_roster(body: RosterSet, actor: Planner, request: Request, db: DbSession) -> RosterOut:
    today = att.today_local()
    if min(body.dates) < today:
        raise HTTPException(422, "You can plan from today on. Past days are not changed.")
    shift = None
    if body.shift_id is not None and not body.clear:
        shift = db.get(Shift, body.shift_id)
        if shift is None:
            raise HTTPException(422, "That shift does not exist.")
    employees = [employee_in_scope(db, actor, eid) for eid in dict.fromkeys(body.employee_ids)]
    for e in employees:
        if shift is not None and shift.branch_id != e.branch_id:
            raise HTTPException(422, f"The shift {shift.name} belongs to another branch than {e.full_name}.")
    changed = 0
    for e in employees:
        for day in sorted(set(body.dates)):
            entry = db.scalar(select(RosterEntry).where(RosterEntry.employee_id == e.id, RosterEntry.work_date == day))
            if body.clear:
                if entry is not None:
                    db.delete(entry)
                    changed += 1
            elif entry is None:
                db.add(RosterEntry(employee_id=e.id, work_date=day, shift_id=body.shift_id))
                changed += 1
            elif entry.shift_id != body.shift_id:
                entry.shift_id = body.shift_id
                changed += 1
    db.flush()
    att.forget_roster(db)
    audit.record(
        db,
        "roster_changed",
        user=actor,
        entity="roster",
        details={
            "people": len(employees),
            "days": len(set(body.dates)),
            "changed": changed,
            "shift": shift.name if shift else ("usual" if body.clear else "rest day"),
        },
        request=request,
    )
    for e in employees:  # tell each person whose plan changed
        notes.notify(db, e.user_id, kind="roster_changed", title="Your shift plan changed", body=f"{min(body.dates)} to {max(body.dates)}", link="/attendance")
    db.commit()
    return get_roster(actor, db, start=min(body.dates), end=max(body.dates))


# ---------------------------------------------------------------- swaps


def _get(db: Session, swap_id: uuid.UUID) -> SwapRequest:
    swap = db.get(SwapRequest, swap_id)
    if swap is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Swap request not found.")
    return swap


def _plan_ids(employee: Employee, day: date) -> uuid.UUID | None:
    shift = att.shift_on(employee, day)
    return shift.id if shift else None


@router.get("/colleagues", response_model=list[EmployeeRef], summary="Colleagues of my branch I can ask to swap with")
def colleagues(user: EmployeeUser, db: DbSession) -> list[EmployeeRef]:
    me = att.own_employee(user)
    rows = db.scalars(
        select(Employee)
        .where(Employee.branch_id == me.branch_id, Employee.status != "inactive", Employee.id != me.id, Employee.user_id.is_not(None))
        .order_by(Employee.full_name)
    )
    return [EmployeeRef.model_validate(e) for e in rows.unique()]


@router.post("/swaps", response_model=SwapOut, status_code=status.HTTP_201_CREATED, summary="Ask a colleague to swap a day")
def create_swap(body: SwapCreate, user: EmployeeUser, request: Request, db: DbSession) -> SwapOut:
    me = att.own_employee(user)
    partner = db.get(Employee, body.partner_id)
    if partner is None or partner.status == "inactive" or partner.id == me.id:
        raise HTTPException(422, "Choose a colleague.")
    if partner.branch_id != me.branch_id:
        raise HTTPException(422, "You can only swap with someone of your own branch.")
    if body.work_date <= att.today_local():
        raise HTTPException(422, "Choose a day after today.")
    if _plan_ids(me, body.work_date) == _plan_ids(partner, body.work_date):
        raise HTTPException(422, "You both have the same plan that day, so there is nothing to swap.")
    clash = db.scalar(
        select(SwapRequest.id).where(
            SwapRequest.work_date == body.work_date,
            SwapRequest.status.in_(("pending_partner", "pending_manager")),
            or_(SwapRequest.requester_id.in_((me.id, partner.id)), SwapRequest.partner_id.in_((me.id, partner.id))),
        )
    )
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "One of you already has a swap waiting for that day.")
    swap = SwapRequest(requester_id=me.id, partner_id=partner.id, work_date=body.work_date, reason=body.reason, status="pending_partner")
    db.add(swap)
    db.flush()
    audit.record(
        db,
        "swap_requested",
        user=user,
        entity="swap",
        entity_id=swap.id,
        details={"date": str(body.work_date), "partner": partner.employee_code},
        request=request,
    )
    notes.notify(
        db,
        partner.user_id,
        kind="swap_requested",
        title=f"{me.full_name} asks to swap {att.nice_date(body.work_date)} with you",
        body=body.reason,
        link="/attendance",
        entity="swap",
        entity_id=swap.id,
    )
    db.commit()
    db.refresh(swap)
    return SwapOut.model_validate(swap)


@router.get("/swaps", response_model=list[SwapOut], dependencies=[AnyAttendance], summary="Swap requests I may see")
def list_swaps(user: CurrentUser, db: DbSession, status_filter: Annotated[str | None, Query(alias="status")] = None) -> list[SwapOut]:
    query = select(SwapRequest).join(Employee, SwapRequest.requester_id == Employee.id)
    if user_scope(user) == Scope.SELF:
        mine = db.scalar(select(Employee.id).where(Employee.user_id == user.id))
        query = query.where(or_(SwapRequest.requester_id == mine, SwapRequest.partner_id == mine))
    else:
        from app.api.scope import limit_to_scope

        query = limit_to_scope(query, user)
    if status_filter:
        query = query.where(SwapRequest.status == status_filter)
    return [SwapOut.model_validate(s) for s in db.scalars(query.order_by(SwapRequest.created_at.desc()).limit(100)).unique()]


def _managers_of(db: Session, employee: Employee) -> list[User]:
    return alerts.branch_managers(db, employee.branch_id) + alerts.hr_staff(db)


@router.post("/swaps/{swap_id}/answer", response_model=SwapOut, summary="The colleague accepts or declines")
def answer_swap(swap_id: uuid.UUID, body: SwapAnswer, user: EmployeeUser, request: Request, db: DbSession) -> SwapOut:
    swap = _get(db, swap_id)
    if swap.partner.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Swap request not found.")
    if swap.status != "pending_partner":
        raise HTTPException(status.HTTP_409_CONFLICT, "This request is no longer waiting for you.")
    swap.partner_answered_at = utcnow()
    if body.accept:
        swap.status = "pending_manager"
        for m in _managers_of(db, swap.requester):
            notes.notify(
                db,
                m.id,
                kind="swap_for_approval",
                title=f"Swap to approve: {swap.requester.full_name} and {swap.partner.full_name}, {att.nice_date(swap.work_date)}",
                link="/attendance",
                entity="swap",
                entity_id=swap.id,
            )
        notes.notify(
            db,
            swap.requester.user_id,
            kind="swap_accepted",
            title=f"{swap.partner.full_name} agreed to swap {att.nice_date(swap.work_date)}. A manager decides next.",
            link="/attendance",
            entity="swap",
            entity_id=swap.id,
        )
    else:
        swap.status, swap.decision_comment = "rejected", "Declined by your colleague."
        notes.notify(
            db,
            swap.requester.user_id,
            kind="swap_declined",
            title=f"{swap.partner.full_name} cannot swap {att.nice_date(swap.work_date)}",
            link="/attendance",
            entity="swap",
            entity_id=swap.id,
        )
    audit.record(db, "swap_answered", user=user, entity="swap", entity_id=swap.id, details={"accept": body.accept}, request=request)
    db.commit()
    db.refresh(swap)
    return SwapOut.model_validate(swap)


def _check_decider(db: Session, actor: User, swap: SwapRequest) -> None:
    employee_in_scope(db, actor, swap.requester_id)
    if swap.status != "pending_manager":
        raise HTTPException(status.HTTP_409_CONFLICT, "This request is not waiting for a manager.")
    if actor.id in (swap.requester.user_id, swap.partner.user_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot decide a swap you are part of.")


@router.post("/swaps/{swap_id}/approve", response_model=SwapOut, summary="Approve: the two people take each other's plan for that day")
def approve_swap(swap_id: uuid.UUID, body: SwapDecision, actor: Approver, request: Request, db: DbSession) -> SwapOut:
    swap = _get(db, swap_id)
    _check_decider(db, actor, swap)
    if swap.work_date <= att.today_local():
        raise HTTPException(422, "That day has started or passed. Reject this request.")
    a, b = swap.requester, swap.partner
    plan_a, plan_b = _plan_ids(a, swap.work_date), _plan_ids(b, swap.work_date)
    if plan_a == plan_b:
        raise HTTPException(status.HTTP_409_CONFLICT, "The plans changed and are now the same. Reject this request.")
    for employee, new_plan in ((a, plan_b), (b, plan_a)):
        entry = db.scalar(select(RosterEntry).where(RosterEntry.employee_id == employee.id, RosterEntry.work_date == swap.work_date))
        if entry is None:
            db.add(RosterEntry(employee_id=employee.id, work_date=swap.work_date, shift_id=new_plan))
        else:
            entry.shift_id = new_plan
    db.flush()
    att.forget_roster(db)
    swap.status, swap.decided_by_id, swap.decided_at, swap.decision_comment = "approved", actor.id, utcnow(), body.comment
    audit.record(db, "swap_approved", user=actor, entity="swap", entity_id=swap.id, details={"date": str(swap.work_date)}, request=request)
    for e in (a, b):
        notes.notify(
            db,
            e.user_id,
            kind="swap_approved",
            title=f"Swap approved for {att.nice_date(swap.work_date)}",
            body=body.comment,
            link="/attendance",
            entity="swap",
            entity_id=swap.id,
        )
    db.commit()
    db.refresh(swap)
    return SwapOut.model_validate(swap)


@router.post("/swaps/{swap_id}/reject", response_model=SwapOut, summary="Reject; a comment is required")
def reject_swap(swap_id: uuid.UUID, body: SwapDecision, actor: Approver, request: Request, db: DbSession) -> SwapOut:
    if not body.comment or len(body.comment.strip()) < 3:
        raise HTTPException(422, "Please write a comment so the employees know why.")
    swap = _get(db, swap_id)
    _check_decider(db, actor, swap)
    swap.status, swap.decided_by_id, swap.decided_at, swap.decision_comment = "rejected", actor.id, utcnow(), body.comment.strip()
    audit.record(db, "swap_rejected", user=actor, entity="swap", entity_id=swap.id, request=request)
    for e in (swap.requester, swap.partner):
        notes.notify(
            db,
            e.user_id,
            kind="swap_rejected",
            title=f"Swap not approved for {att.nice_date(swap.work_date)}",
            body=swap.decision_comment,
            link="/attendance",
            entity="swap",
            entity_id=swap.id,
        )
    db.commit()
    db.refresh(swap)
    return SwapOut.model_validate(swap)


@router.post("/swaps/{swap_id}/cancel", response_model=SwapOut, summary="The person who asked cancels a waiting swap")
def cancel_swap(swap_id: uuid.UUID, user: EmployeeUser, request: Request, db: DbSession) -> SwapOut:
    swap = _get(db, swap_id)
    if swap.requester.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Swap request not found.")
    if swap.status not in ("pending_partner", "pending_manager"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a waiting request can be cancelled.")
    swap.status = "cancelled"
    audit.record(db, "swap_cancelled", user=user, entity="swap", entity_id=swap.id, request=request)
    db.commit()
    db.refresh(swap)
    return SwapOut.model_validate(swap)
