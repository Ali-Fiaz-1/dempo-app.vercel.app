"""My Wallet: one person's month in numbers (salary, days, estimated take-home, tasks).

The take-home is an ESTIMATE: salary minus one day's pay (salary / working days of the month) for each absent day. Approved leave and
holidays are paid. Late arrivals, tax, bonus and advances are not part of it. It is not a payslip.
"""

import calendar
from datetime import date, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Attendance, Employee, Task
from app.services import attendance_service as att

TASK_STATES = ("todo", "in_progress", "review", "done")


def month_range(month: str | None) -> tuple[date, date]:
    today = att.today_local()
    if month:
        year, mon = (int(x) for x in month.split("-"))
    else:
        year, mon = today.year, today.month
    return date(year, mon, 1), date(year, mon, calendar.monthrange(year, mon)[1])


def task_counts(db: Session, query, start: date, end: date) -> dict:
    """Counts of the tasks due in the month, by board column, plus how many are overdue."""
    first, last = att.at_local(start, time.min), att.at_local(end + timedelta(days=1), time.min)
    tasks = list(db.scalars(query.where(Task.due_at >= first, Task.due_at < last)).unique())
    now = att.utcnow()
    counts = {s: sum(1 for t in tasks if t.status == s) for s in TASK_STATES}
    counts["total"] = len(tasks)
    counts["overdue"] = sum(1 for t in tasks if t.status != "done" and t.due_at < now)
    return counts


def month_summary(db: Session, employee: Employee, start: date, end: date) -> dict:
    today = att.today_local()
    records = {
        a.work_date: a
        for a in db.scalars(select(Attendance).where(Attendance.employee_id == employee.id, Attendance.work_date >= start, Attendance.work_date <= end))
    }
    holidays = att.holidays_between(db, start, end)
    leave = att.approved_leave_days(db, [employee.id], start, end)
    planned = present = late = absent = leave_days = 0
    day = start
    while day <= end:
        holiday = att.holiday_name(holidays, employee.branch_id, day)
        counted = (not employee.joining_date or day >= employee.joining_date) and att.works_on(employee, day) and not holiday
        if counted:
            planned += 1
        if day <= today:
            status = att.derive_status(
                employee=employee, record=records.get(day), day=day, today=today, leave_type=leave.get((employee.id, day)), holiday=holiday
            )
            present += status in ("present", "late")
            late += status == "late"
            absent += status == "absent"
            leave_days += status == "leave"
        day += timedelta(days=1)
    salary = employee.monthly_salary
    per_day = deduction = take_home = None
    if salary is not None and planned:
        cents = Decimal("0.01")
        per_day = (Decimal(salary) / planned).quantize(cents, ROUND_HALF_UP)
        deduction = (per_day * absent).quantize(cents, ROUND_HALF_UP)
        take_home = max(Decimal(0), Decimal(salary) - deduction)
    return {
        "month": start.strftime("%Y-%m"),
        "monthly_salary": salary,
        "working_days": planned,
        "days_present": present,
        "late_days": late,
        "absent_days": absent,
        "leave_days": leave_days,
        "pay_per_day": per_day,
        "deduction": deduction,
        "estimated_take_home": take_home,
        "month_finished": end < today,
    }
