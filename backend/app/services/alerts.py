"""Alerts (Part 4.2, ALRT-01 to ALRT-10).

Rules and who is told:

| kind            | severity | trigger                                                    | told                       |
|-----------------|----------|------------------------------------------------------------|----------------------------|
| inactivity      | critical | state Inactive (no movement 15 min, configurable)          | employee, branch manager   |
| bad_posture     | medium   | Bad posture 10 minutes in a row                            | employee (with advice)     |
| score_drop      | high     | live score 15 points below the 7-working-day average,      | branch manager             |
|                 |          | checked at mid-shift and at shift end                      |                            |
| camera_offline  | medium   | see camera_health                                          | Super Admin, branch manager|
| restricted_zone | high     | a person inside a restricted zone                          | branch manager, Super Admin|
| late            | low      | checked in after the grace period                          | branch manager             |
| face_mismatch   | high     | a face check-in did not match                              | branch manager, Super Admin, HR |
| overwork        | medium   | still at the seat 60 min after the shift ends              | employee, branch manager   |

ALRT-10: the same kind for the same employee (or the same camera or zone) is not raised again within 30 minutes.
ALRT-01: every alert is stored first and reaches the open app through the notification counter, which the app polls every
5 to 10 seconds. Critical alerts are also e-mailed (can be switched off in Settings).

Posture rules run when the AI sends results. The time-based rules (score drop, late, overwork) run when a manager's app
asks for notifications and when `run_time_rules` is called (the scheduler on the final server).
"""

import time as _time
import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import RoleKey
from app.models import Alert, Attendance, Employee, PostureEvent, Role, User
from app.services import attendance_service as att
from app.services import company_settings as company
from app.services import email as mail
from app.services import notifications as notes
from app.services import push, webhooks

KINDS = {
    "inactivity": "Inactivity",
    "bad_posture": "Bad posture",
    "score_drop": "Score drop",
    "camera_offline": "Camera offline",
    "restricted_zone": "Restricted area",
    "late": "Late arrival",
    "face_mismatch": "Face mismatch",
    "face_duplicate": "Face enrolment conflict",
    "overwork": "Overwork",
}
SEVERITIES = ("low", "medium", "high", "critical")
POSTURE_ADVICE = "Sit back, relax your shoulders, keep the screen at eye level, and take a short stretch break."

# ---------------------------------------------------------------- who is told


def _users_by_role(db: Session, keys: list[str], branch_id: uuid.UUID | None = None) -> list[User]:
    query = select(User).join(Role, Role.id == User.role_id).where(Role.key.in_(keys), User.is_active.is_(True))
    if branch_id is not None:
        query = query.where(User.branch_id == branch_id)
    return list(db.scalars(query).unique())


def branch_managers(db: Session, branch_id: uuid.UUID | None) -> list[User]:
    if branch_id is None:
        return []
    return _users_by_role(db, [RoleKey.BRANCH_MANAGER], branch_id)


def admins(db: Session) -> list[User]:
    return _users_by_role(db, [RoleKey.SUPER_ADMIN])


def hr_staff(db: Session) -> list[User]:
    return _users_by_role(db, [RoleKey.HR_MANAGER])


def employee_user(employee: Employee) -> list[User]:
    return [employee.user] if employee.user is not None and employee.user.is_active else []


# ---------------------------------------------------------------- raising an alert


def raise_alert(
    db: Session,
    *,
    kind: str,
    severity: str,
    title: str,
    recipients: Iterable[User],
    body: str | None = None,
    employee: Employee | None = None,
    branch_id: uuid.UUID | None = None,
    entity: str | None = None,
    entity_id: object = None,
    link: str | None = None,
    dedupe_key: str | None = None,
    at: datetime | None = None,
) -> Alert | None:
    """Store an alert and tell its recipients. Returns None when it is a repeat (ALRT-10) or has no recipient."""
    now = min(at, att.utcnow()) if at else att.utcnow()
    people = {u.id: u for u in recipients}
    if not people:
        return None
    if dedupe_key is not None and db.scalar(select(Alert.id).where(Alert.dedupe_key == dedupe_key)) is not None:
        return None
    window = now - timedelta(minutes=company.get(db).alert_repeat_minutes)
    same = select(Alert.id).where(Alert.kind == kind, Alert.triggered_at > window)
    if employee is not None:
        same = same.where(Alert.employee_id == employee.id)
    elif entity_id is not None:
        same = same.where(Alert.entity_id == str(entity_id))
    if db.scalar(same.limit(1)) is not None:
        return None
    alert = Alert(
        kind=kind, severity=severity, title=title[:200], body=body, employee_id=employee.id if employee else None,
        branch_id=branch_id or (employee.branch_id if employee else None), entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None, link=link, dedupe_key=dedupe_key, triggered_at=now,
    )
    db.add(alert)
    db.flush()
    for user in people.values():
        notes.notify(
            db, user.id, kind=kind, title=title, body=body, category="alert", severity=severity, link=link or "/alerts",
            entity="alert", entity_id=alert.id, dedupe_key=f"alert:{alert.id}",
        )
    if severity == "critical" and company.get(db).alert_email_critical:
        for user in people.values():
            mail.send_email(user.email, f"[DEMPO critical] {title}", f"{title}\n\n{body or ''}\n\nOpen DEMPO, go to Alerts and mark it as seen.")
    push.notify_users(db, people.keys(), title=title, body=body, link=link or "/alerts", severity=severity)
    webhooks.emit(db, "alert", {
        "id": str(alert.id), "kind": kind, "severity": severity, "title": title, "body": body,
        "employee": employee.full_name if employee else None, "branch_id": str(alert.branch_id) if alert.branch_id else None,
        "triggered_at": now.isoformat() + "Z",
    })
    return alert


def visible_to(user: User, query):
    """The alert history a user may see: Super Admin and HR everything, a Branch Manager their branch, an employee their own."""
    from app.api.deps import allowed_branch_ids, has_permission
    from app.core.permissions import P

    if has_permission(user, P.ALERTS_VIEW):
        from app.api.deps import user_scope
        from app.api.scope import led_team_member_ids
        from app.core.permissions import Scope

        if user_scope(user) == Scope.TEAM:
            return query.where(Alert.employee_id.in_(led_team_member_ids(user)))
        allowed = allowed_branch_ids(user)
        return query if allowed is None else query.where(Alert.branch_id.in_(allowed))
    if user.employee is None:
        return query.where(Alert.id.is_(None))
    return query.where(Alert.employee_id == user.employee.id, Alert.kind.in_(["inactivity", "bad_posture", "overwork"]))


# ---------------------------------------------------------------- posture rules (run when the AI sends results)


def check_posture(db: Session, latest: dict[uuid.UUID, datetime]) -> int:
    """`latest` = the newest per-minute result time per employee in the batch. Returns the number of alerts raised."""
    if not latest:
        return 0
    cfg = company.get(db)
    raised = 0
    for employee_id, ref in latest.items():
        employee = db.get(Employee, employee_id)
        if employee is None or employee.status == "inactive":
            continue
        need_bad, need_idle = cfg.alert_bad_posture_minutes, 1 + max(0, cfg.alert_inactivity_minutes - 15)
        want = max(need_bad, need_idle)
        rows = list(db.scalars(
            select(PostureEvent).where(
                PostureEvent.employee_id == employee_id, PostureEvent.kind == "minute",
                PostureEvent.captured_at <= ref, PostureEvent.captured_at >= ref - timedelta(minutes=want + 2),
            ).order_by(PostureEvent.captured_at.desc()).limit(want)
        ))
        idle = rows[:need_idle]
        if len(idle) == need_idle and all(r.activity == "inactive" for r in idle):
            raised += bool(raise_alert(
                db, kind="inactivity", severity="critical", employee=employee, at=ref, link="/live",
                title=f"{employee.full_name} is not active at the seat",
                body=f"No movement for {cfg.alert_inactivity_minutes} minutes at the seat.",
                recipients=employee_user(employee) + branch_managers(db, employee.branch_id),
            ))
        bad = rows[:need_bad]
        if len(bad) == need_bad and all(r.posture == "bad" for r in bad):
            raised += bool(raise_alert(
                db, kind="bad_posture", severity="medium", employee=employee, at=ref, link="/scores",
                title=f"Bad posture for {need_bad} minutes", body=POSTURE_ADVICE, recipients=employee_user(employee),
            ))
    return raised


def restricted_zone(db: Session, camera, zone, people: int, at: datetime) -> bool:
    """The AI saw `people` person(s) inside a restricted zone (ALRT-06)."""
    recipients = branch_managers(db, camera.branch_id) + admins(db)
    alert = raise_alert(
        db, kind="restricted_zone", severity="high", branch_id=camera.branch_id, entity="zone", entity_id=zone.id, at=at,
        title=f"Someone is in a restricted area: {zone.name}",
        body=f"{people} {'person' if people == 1 else 'people'} seen on camera {camera.name}.",
        link=f"/cameras/{camera.id}", recipients=recipients,
    )
    return alert is not None


def face_mismatch(db: Session, employee: Employee) -> None:
    raise_alert(
        db, kind="face_mismatch", severity="high", employee=employee, link="/employees",
        title=f"Face did not match for {employee.full_name}",
        body="Someone may be trying to check in with another person's account.",
        recipients=branch_managers(db, employee.branch_id) + admins(db) + hr_staff(db),
    )


def camera_offline(db: Session, camera, recipients: list[User], title: str, body: str) -> None:
    raise_alert(
        db, kind="camera_offline", severity="medium", branch_id=camera.branch_id, entity="camera", entity_id=camera.id,
        title=title, body=body, link=f"/cameras/{camera.id}", recipients=recipients,
    )


# ---------------------------------------------------------------- time-based rules


def _score_drop(db: Session, employees: list[Employee], now: datetime) -> int:
    """ALRT-04: evaluated at mid-shift and at shift end (within the hour after each)."""
    from app.services import scoring

    today = att.today_local()
    due: list[tuple[Employee, str]] = []
    for e in employees:
        shift = att.shift_on(e, today)
        if shift is None:
            continue
        start, end = att.at_local(today, shift.start_time), att.at_local(today, shift.end_time)
        mid = start + (end - start) / 2
        for point, moment in (("mid", mid), ("end", end)):
            if moment <= now < moment + timedelta(hours=1):
                due.append((e, point))
    if not due:
        return 0
    cfg = company.get(db)
    people = [e for e, _ in {(e.id, p): (e, p) for e, p in due}.values()]
    rows = scoring.ensure(db, list({e.id: e for e in people}.values()), today - timedelta(days=14), today)
    by_employee: dict = {}
    for s in rows:
        by_employee.setdefault(s.employee_id, []).append(s)
    raised = 0
    for e, point in due:
        scores = sorted(by_employee.get(e.id, []), key=lambda s: s.work_date)
        live = next((s for s in scores if s.work_date == today), None)
        history = [s.score for s in scores if s.work_date < today][-7:]
        if live is None or len(history) < 3:
            continue
        average = sum(history) / len(history)
        if live.score <= average - cfg.alert_score_drop_points:
            when = "checked in the middle of the shift" if point == "mid" else "checked at the end of the shift"
            raised += bool(raise_alert(
                db, kind="score_drop", severity="high", employee=e, link="/scores", dedupe_key=f"score_drop:{e.id}:{today}:{point}",
                title=f"{e.full_name}'s score dropped to {live.score:.1f}",
                body=f"{average - live.score:.1f} points below the 7-day average of {average:.1f} ({when}).",
                recipients=branch_managers(db, e.branch_id) or admins(db),
            ))
    return raised


def _late_and_overwork(db: Session, employees: list[Employee], now: datetime) -> int:
    today = att.today_local()
    by_id = {e.id: e for e in employees if att.shift_on(e, today) is not None}
    if not by_id:
        return 0
    cfg = company.get(db)
    raised = 0
    for record in db.scalars(select(Attendance).where(Attendance.work_date == today, Attendance.employee_id.in_(list(by_id)))):
        e = by_id[record.employee_id]
        if record.check_in_at is not None and record.late_minutes > 0:
            raised += bool(raise_alert(
                db, kind="late", severity="low", employee=e, link="/attendance", dedupe_key=f"late:{e.id}:{today}",
                at=record.check_in_at, title=f"{e.full_name} arrived {record.late_minutes} min late",
                body=f"Checked in at {att.nice_time(record.check_in_at)}; the shift starts at {att.nice_time(att.shift_on(e, today).start_time)}.",
                recipients=branch_managers(db, e.branch_id),
            ))
        end = att.at_local(today, att.shift_on(e, today).end_time)
        if (
            record.check_in_at is not None and record.check_out_at is None and record.last_detected_at is not None
            and now - record.last_detected_at <= timedelta(minutes=10) and now >= end + timedelta(minutes=cfg.alert_overwork_minutes)
        ):
            over = att.minutes_between(end, record.last_detected_at)
            raised += bool(raise_alert(
                db, kind="overwork", severity="medium", employee=e, link="/attendance", dedupe_key=f"overwork:{e.id}:{today}",
                title=f"{e.full_name} is still working {over} min after the shift",
                body="Check the workload and make sure they get rest.",
                recipients=employee_user(e) + branch_managers(db, e.branch_id),
            ))
    return raised


def run_time_rules(db: Session, employees: list[Employee], now: datetime | None = None) -> int:
    now = now or att.utcnow()
    return _score_drop(db, employees, now) + _late_and_overwork(db, employees, now)


_last_run: dict[uuid.UUID, float] = {}


def evaluate_for_user(db: Session, user: User) -> None:
    """Called when a manager's app asks for notifications: runs the time-based rules for their branch at most once a minute."""
    from app.api.deps import has_permission
    from app.api.scope import scoped_employees
    from app.core.permissions import P

    if not has_permission(user, P.ALERTS_VIEW):
        return
    if _time.monotonic() - _last_run.get(user.id, -1e9) < 60:
        return
    _last_run[user.id] = _time.monotonic()
    employees = list(db.scalars(scoped_employees(user).where(Employee.status != "inactive")).unique())
    run_time_rules(db, employees)
