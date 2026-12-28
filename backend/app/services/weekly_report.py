"""The weekly summary e-mail for managers: the last seven days of the people each manager looks after.

Sent by the nightly job on Mondays when a Super Admin has turned it on (Settings). Each week is sent once.
"""

from datetime import date, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import has_permission
from app.api.scope import scoped_employees
from app.core.permissions import P
from app.models import Attendance, AuditLog, Employee, Recognition, Task, User
from app.services import attendance_service as att
from app.services import audit, email, scoring
from app.services import company_settings as company


def last_week() -> tuple[date, date]:
    """The seven days that ended yesterday."""
    end = att.today_local() - timedelta(days=1)
    return end - timedelta(days=6), end


def build(db: Session, user: User, start: date, end: date) -> tuple[str, str] | None:
    """(subject, text) for this manager, or None when they look after nobody."""
    employees = [e for e in db.scalars(scoped_employees(user).where(Employee.status != "inactive")).unique() if e.user_id != user.id]
    if not employees:
        return None
    ids = [e.id for e in employees]
    by_id = {e.id: e for e in employees}
    scores: dict = {}
    for s in scoring.ensure(db, employees, start, end):
        scores.setdefault(s.employee_id, []).append(s.score)
    averages = sorted(((sum(v) / len(v), by_id[k].full_name) for k, v in scores.items()), reverse=True)
    low_below = scoring.Rules(db).on(end).low_performer_below
    counts = dict(db.execute(
        select(Attendance.status, func.count()).where(Attendance.employee_id.in_(ids), Attendance.work_date >= start, Attendance.work_date <= end)
        .group_by(Attendance.status)
    ).all())
    lo, hi = att.at_local(start, time.min), att.at_local(end + timedelta(days=1), time.min)
    done = db.scalar(select(func.count()).select_from(Task).where(Task.assignee_id.in_(ids), Task.completed_at >= lo, Task.completed_at < hi)) or 0
    praised = db.scalar(select(func.count()).select_from(Recognition).where(
        Recognition.employee_id.in_(ids), Recognition.created_at >= lo, Recognition.created_at < hi)) or 0
    leave = len(att.approved_leave_days(db, ids, start, end))

    period = f"{att.nice_date(start)} to {att.nice_date(end)}"
    name = company.get(db).company_name
    lines = [
        f"Hello {user.full_name},", "", f"Your weekly summary for {period} ({len(employees)} people).", "",
        f"Average score: {sum(a for a, _ in averages) / len(averages):.1f}" if averages else "Average score: no scores this week",
        f"Days present: {counts.get('present', 0) + counts.get('late', 0)} (late: {counts.get('late', 0)})",
        f"Days absent: {counts.get('absent', 0)}", f"Days on approved leave: {leave}",
        f"Tasks completed: {done}", f"Recognitions given: {praised}",
    ]
    if averages:
        lines += ["", "Best this week:"] + [f"  {a:.1f}  {n}" for a, n in averages[:3]]
    low = [(a, n) for a, n in averages if a < low_below]
    if low:
        lines += ["", f"May need help (average under {low_below:.0f}):"] + [f"  {a:.1f}  {n}" for a, n in reversed(low[-5:])]
    lines += ["", "Open DEMPO > Reports for the details."]
    return f"{name}: weekly summary, {period}", "\n".join(lines)


def send_weekly(db: Session) -> dict:
    """One e-mail to every manager who may see reports. Does nothing when off or already sent for this week."""
    if not company.get(db).weekly_report_enabled:
        return {"sent": 0, "reason": "off"}
    start, end = last_week()
    key = start.isoformat()
    if db.scalar(select(AuditLog.id).where(AuditLog.action == "weekly_report_sent", AuditLog.entity_id == key).limit(1)):
        return {"sent": 0, "reason": "already sent"}
    sent = 0
    for user in db.scalars(select(User).where(User.is_active.is_(True))).unique():
        if not has_permission(user, P.REPORTS_VIEW):
            continue
        message = build(db, user, start, end)
        if message and email.send_email(user.email, *message):
            sent += 1
    if sent:
        audit.record(db, "weekly_report_sent", actor_email="scheduler", entity="report", entity_id=key, details={"emails": sent})
    db.commit()
    return {"sent": sent}
