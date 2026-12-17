"""My Wallet: my salary, my days and my tasks for a month."""

import re
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import Task
from app.services import wallet

router = APIRouter(prefix="/wallet", tags=["Wallet"])
NOTE = (
    "An estimate, not a payslip: one day's pay is taken off for each absent day. "
    "Approved leave and holidays are paid. Tax, bonus and advances are not included."
)


class TaskCounts(BaseModel):
    todo: int
    in_progress: int
    review: int
    done: int
    total: int
    overdue: int


class WalletOut(BaseModel):
    month: str
    employee_name: str
    employee_code: str
    monthly_salary: Decimal | None
    working_days: int
    days_present: int
    late_days: int
    absent_days: int
    leave_days: int
    pay_per_day: Decimal | None
    deduction: Decimal | None
    estimated_take_home: Decimal | None
    month_finished: bool
    tasks: TaskCounts
    note: str


@router.get("", response_model=WalletOut, summary="My salary, days and tasks for a month (estimate, not a payslip)")
def my_wallet(user: CurrentUser, db: DbSession, month: str | None = Query(default=None, description="YYYY-MM; this month if empty")) -> WalletOut:
    if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Month must look like 2026-12.")
    employee = user.employee
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You have no employee record, so there is no wallet.")
    start, end = wallet.month_range(month)
    data = wallet.month_summary(db, employee, start, end)
    counts = wallet.task_counts(db, select(Task).where(Task.assignee_id == employee.id), start, end)
    return WalletOut(
        **data,
        employee_name=employee.full_name,
        employee_code=employee.employee_code,
        tasks=TaskCounts(**counts),
        note=NOTE,
    )
