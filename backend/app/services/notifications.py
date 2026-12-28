"""ALRT-09: the notification centre, reminders and announcement entries.

Notifications are stored per user. Reminders are *time based* (shift start plus grace, 24 hours before a task is due),
and the staging host has no always-running scheduler, so they are created when they become due the next time
anything asks for that user's notifications (the app polls every 5 to 10 seconds), or when the Super Admin runs
POST /notifications/run-reminders (on the final server a scheduler calls that every minute). A dedupe key makes sure
each reminder is created only once.
"""

import uuid
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import has_permission
from app.core.config import settings
from app.core.permissions import P
from app.models import Announcement, Employee, Notification, Task, User
from app.services import (
    alerts,
    camera_health,
    meetings_service,  # noqa: E402
)
from app.services import announcements as annc
from app.services import attendance_service as att


def notify(
    db: Session,
    user_id: uuid.UUID | None,
    *,
    kind: str,
    title: str,
    body: str | None = None,
    category: str = "info",
    link: str | None = None,
    entity: str | None = None,
    entity_id: object = None,
    dedupe_key: str | None = None,
    severity: str | None = None,
) -> Notification | None:
    """Store one notification. Nothing happens if there is no user, or the dedupe key was used before for this user."""
    if user_id is None:
        return None
    if dedupe_key is not None:
        exists = db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.dedupe_key == dedupe_key))
        if exists is not None:
            return None
    item = Notification(
        user_id=user_id, kind=kind, title=title[:200], body=body, category=category, link=link, entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None, dedupe_key=dedupe_key, severity=severity,
        created_at=att.utcnow(),
    )
    db.add(item)
    db.flush()
    return item


# ---------------------------------------------------------------- reminders


def _checkin_reminder(db: Session, user: User) -> None:
    """Attendance reminder: shift start + grace has passed on a working day and the employee has not checked in."""
    employee = user.employee
    if employee is None or employee.status == "inactive" or not has_permission(user, P.ATTENDANCE_SELF):
        return
    day, now = att.today_local(), att.utcnow()
    shift = att.shift_on(employee, day)
    if shift is None:
        return
    due = att.at_local(day, shift.start_time) + timedelta(minutes=shift.grace_minutes)
    if not (due <= now < att.at_local(day, shift.end_time)):
        return
    if not att.works_on(employee, day) or att.holiday_name(att.holidays_between(db, day, day), employee.branch_id, day):
        return
    if att.approved_leave_days(db, [employee.id], day, day):
        return
    record = att.get_record(db, employee.id, day)
    if record is not None and record.check_in_at is not None:
        return
    notify(
        db, user.id, kind="checkin_reminder", category="reminder", title="You have not checked in yet",
        body=f"Your shift started at {att.nice_time(shift.start_time)}. Please check in.", link="/attendance",
        entity="attendance", dedupe_key=f"checkin:{day.isoformat()}",
    )


def _task_due_reminders(db: Session, employee_ids: list[uuid.UUID] | None = None) -> None:
    """TASK-04: the assignee is reminded once, 24 hours before the due time, if the task is not yet sent to Review."""
    now = att.utcnow()
    query = select(Task).where(
        Task.status.in_(("todo", "in_progress")), Task.due_at > now, Task.due_at <= now + timedelta(hours=settings.task_reminder_hours)
    )
    if employee_ids is not None:
        query = query.where(Task.assignee_id.in_(employee_ids))
    for task in db.scalars(query).unique():
        notify(
            db, task.assignee.user_id, kind="task_due", category="reminder", title=f"Task due soon: {task.title}",
            body=f"Due {att.nice_date_time(task.due_at)}.", link=f"/tasks/{task.id}",
            entity="task", entity_id=task.id, dedupe_key=f"task_due:{task.id}:{task.due_at.isoformat()}",
        )


# ---------------------------------------------------------------- announcements


def _sync_announcements(db: Session, user: User) -> None:
    """One entry per visible announcement; entries of withdrawn, expired or no-longer-addressed ones are removed."""
    visible = {a.id: a for a in db.scalars(annc.visible_to(user)).unique()}
    stored = {
        n.entity_id: n for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.kind == "announcement"))
    }
    for announcement_id, item in visible.items():
        if str(announcement_id) not in stored:
            notify(
                db, user.id, kind="announcement", title=item.title, body=item.body[:300], link="/announcements",
                entity="announcement", entity_id=announcement_id, dedupe_key=f"announcement:{announcement_id}",
            )
    gone = [n.id for key, n in stored.items() if key not in {str(i) for i in visible}]
    if gone:
        db.execute(delete(Notification).where(Notification.id.in_(gone)))


def remove_announcement(db: Session, announcement: Announcement) -> None:
    db.execute(delete(Notification).where(Notification.kind == "announcement", Notification.entity_id == str(announcement.id)))


# ---------------------------------------------------------------- entry points


def sync_for_user(db: Session, user: User) -> None:
    """Bring one user's notification centre up to date (called before listing or counting)."""
    _checkin_reminder(db, user)
    meetings_service.remind(db, user)
    if user.employee is not None:
        _task_due_reminders(db, [user.employee.id])
    _sync_announcements(db, user)
    camera_health.refresh_for_user(db, user)  # camera-offline alerts reach managers while their app is open
    alerts.evaluate_for_user(db, user)  # score drop, late and overwork alerts (ALRT-04)
    db.flush()


def run_reminders(db: Session) -> dict[str, int]:
    """Create every reminder that is due now, for everyone (scheduler or Super Admin)."""
    before = db.query(Notification).count()
    users = db.scalars(select(User).join(Employee, Employee.user_id == User.id).where(User.is_active.is_(True))).unique()
    for user in users:
        _checkin_reminder(db, user)
    _task_due_reminders(db)
    db.flush()
    return {"created": db.query(Notification).count() - before}
