"""Daily efficiency score (Annex B.3, SCOR-01 to SCOR-08).

For one employee and one working day (leave, holiday and weekly-off days are not scored):

- Attendance = 100 x present minutes inside the shift / scheduled shift minutes, at most 100.
- Active time = 100 x Working minutes / (present minutes - allowed break minutes), at most 100.
- Posture = 100 x Good minutes / (Good + Bad minutes). Uncertain minutes are left out.
- Tasks = 100 x tasks completed on time / tasks due that day. No task due: left out.
- Score = sum(weight x component) / sum(weights of the included components), one decimal.
  No camera data that day: Active time and Posture are left out and the weights re-balance (SCOR-08).

While the shift runs the score is live (recomputed when older than 60 s, SCOR-05): attendance is measured against the shift
minutes so far and only tasks already due count. One hour after the shift end it is final.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Attendance, CompanySettings, DailyScore, Employee, PostureEvent, ScoreRule, Task
from app.services import attendance_service as att

COMPONENTS = ("attendance", "active", "posture", "tasks")
LIVE_SECONDS = 60
FINAL_AFTER = timedelta(hours=1)
BANDS = ("excellent", "good", "needs_improvement", "low")


@dataclass(frozen=True)
class Rule:
    id: object | None
    effective_from: date
    weights: dict[str, int]
    band_excellent: float = 85
    band_good: float = 70
    band_needs_improvement: float = 50
    low_performer_below: float = 70
    goal_score: float = 80

    @staticmethod
    def of(row: ScoreRule) -> "Rule":
        return Rule(
            id=row.id, effective_from=row.effective_from,
            weights={"attendance": row.weight_attendance, "active": row.weight_active, "posture": row.weight_posture, "tasks": row.weight_tasks},
            band_excellent=row.band_excellent, band_good=row.band_good, band_needs_improvement=row.band_needs_improvement,
            low_performer_below=row.low_performer_below, goal_score=row.goal_score,
        )

    def band(self, score: float) -> str:
        if score >= self.band_excellent:
            return "excellent"
        if score >= self.band_good:
            return "good"
        if score >= self.band_needs_improvement:
            return "needs_improvement"
        return "low"


class Rules:
    """All score rules, oldest first; the rule for a day is the newest that starts on or before it."""

    def __init__(self, db: Session):
        self.rows = [Rule.of(r) for r in db.scalars(select(ScoreRule).order_by(ScoreRule.effective_from))]
        company = db.scalars(select(CompanySettings)).first()
        weights = (
            {"attendance": company.weight_attendance, "active": company.weight_active, "posture": company.weight_posture, "tasks": company.weight_tasks}
            if company else {"attendance": 25, "active": 35, "posture": 15, "tasks": 25}
        )
        self.default = Rule(id=None, effective_from=date.min, weights=weights)

    def on(self, day: date) -> Rule:
        rule = self.default
        for r in self.rows:
            if r.effective_from <= day:
                rule = r
        return rule


def combine(components: dict[str, float | None], weights: dict[str, int]) -> float:
    """Annex B.3: a left-out component (None) does not lower the score."""
    used = [(weights[k], v) for k, v in components.items() if v is not None and weights.get(k, 0) > 0]
    total = sum(w for w, _ in used)
    if total == 0:
        return 0.0
    return round(sum(w * v for w, v in used) / total + 1e-9, 1)


def _pct(part: float, whole: float) -> float:
    return round(min(100.0, max(0.0, 100.0 * part / whole)), 1) if whole > 0 else 0.0


def _day_window(day: date) -> tuple[datetime, datetime]:
    return att.at_local(day, time(0, 0)), att.at_local(day + timedelta(days=1), time(0, 0))


def scorable(employee: Employee, day: date, holidays: dict, leave: dict) -> bool:
    return (
        employee.status != "inactive" and att.shift_on(employee, day) is not None
        and (employee.joining_date is None or employee.joining_date <= day)
        and att.works_on(employee, day)
        and not att.holiday_name(holidays, employee.branch_id, day)
        and (employee.id, day) not in leave
    )


def compute_day(db: Session, employees: list[Employee], day: date, rule: Rule, now: datetime | None = None) -> dict:
    """(Re)computes the day's scores of these employees. Returns {employee_id: DailyScore}; unscored days have no row."""
    now = now or att.utcnow()
    holidays = att.holidays_between(db, day, day)
    leave = att.approved_leave_days(db, [e.id for e in employees], day, day)
    existing = {s.employee_id: s for s in db.scalars(
        select(DailyScore).where(DailyScore.work_date == day, DailyScore.employee_id.in_([e.id for e in employees])))}
    wanted = []
    for e in employees:
        if not scorable(e, day, holidays, leave):
            if e.id in existing:
                db.delete(existing.pop(e.id))
            continue
        if now < att.at_local(day, att.shift_on(e, day).start_time):
            continue  # the shift has not started: no score yet
        wanted.append(e)
    if not wanted:
        db.flush()
        return existing
    ids = [e.id for e in wanted]
    start, end = _day_window(day)
    records = {r.employee_id: r for r in db.scalars(select(Attendance).where(Attendance.work_date == day, Attendance.employee_id.in_(ids)))}
    activity: dict = defaultdict(Counter)
    posture: dict = defaultdict(Counter)
    for employee_id, act, pos, n in db.execute(
        select(PostureEvent.employee_id, PostureEvent.activity, PostureEvent.posture, func.count())
        .where(PostureEvent.kind == "minute", PostureEvent.employee_id.in_(ids),
               PostureEvent.captured_at >= start, PostureEvent.captured_at < end)
        .group_by(PostureEvent.employee_id, PostureEvent.activity, PostureEvent.posture)
    ):
        activity[employee_id][act or "unknown"] += n
        posture[employee_id][pos] += n
    tasks = defaultdict(list)
    for t in db.scalars(select(Task).where(Task.assignee_id.in_(ids), Task.due_at >= start, Task.due_at < end)).unique():
        tasks[t.assignee_id].append(t)

    out = dict(existing)
    for e in wanted:
        row = existing.get(e.id) or DailyScore(employee_id=e.id, work_date=day)
        _fill(row, e, day, rule, now, records.get(e.id), activity[e.id], posture[e.id], tasks[e.id])
        if row.id is None or e.id not in existing:
            db.add(row)
        out[e.id] = row
    db.flush()
    return out


def _fill(row: DailyScore, e: Employee, day: date, rule: Rule, now: datetime, record: Attendance | None,
          activity: Counter, posture: Counter, tasks: list[Task]) -> None:
    shift = att.shift_on(e, day)
    shift_start, shift_end = att.at_local(day, shift.start_time), att.at_local(day, shift.end_time)
    scheduled = att.minutes_between(shift_start, shift_end)
    final = now >= shift_end + FINAL_AFTER
    upto = min(now, shift_end)
    measured = scheduled if now >= shift_end else max(1, att.minutes_between(shift_start, upto))
    reasons: list[str] = []

    # ---- attendance
    present = late = early = breaks = 0
    if record is not None and record.check_in_at is not None:
        late, early, breaks = record.late_minutes, record.early_exit_minutes, record.break_minutes
        if record.check_out_at is not None:
            present = record.present_minutes
        else:
            present = max(0, att.minutes_between(max(record.check_in_at, shift_start), upto))
        if late:
            reasons.append(f"late {late} min")
        if early:
            reasons.append(f"left {early} min early")
    else:
        reasons.append("absent" if final else "not checked in yet")
    attendance = _pct(present, measured)
    if present and present < measured and not late and not early:
        reasons.append(f"present {present} of {measured} min")

    # ---- camera: active time and posture
    camera_minutes = sum(activity.values())
    working = activity["working"]
    idle = activity["idle"] + activity["inactive"]
    good, bad = posture["good"], posture["bad"]
    if camera_minutes == 0:
        active = posture_score = None
        reasons.append("no camera data: Active time and Posture left out")
    else:
        allowance = shift.break_allowance_minutes
        active = _pct(working, max(1, present - allowance)) if present else 0.0
        posture_score = _pct(good, good + bad) if good + bad else None
        if idle:
            reasons.append(f"idle {idle} min")
        if bad:
            reasons.append(f"bad posture {bad} min")
    if breaks > shift.break_allowance_minutes:
        reasons.append(f"breaks {breaks - shift.break_allowance_minutes} min over the allowance")

    # ---- tasks
    due = [t for t in tasks if final or t.due_at <= now or _done_at(t) is not None]
    on_time = [t for t in due if (_done_at(t) or datetime.max) <= t.due_at]
    tasks_score = _pct(len(on_time), len(due)) if due else None
    if due:
        reasons.append(f"{len(on_time)} of {len(due)} tasks on time")

    components = {"attendance": attendance, "active": active, "posture": posture_score, "tasks": tasks_score}
    row.branch_id = e.branch_id
    row.attendance, row.active, row.posture, row.tasks = attendance, active, posture_score, tasks_score
    row.weights = dict(rule.weights)
    row.score = combine(components, rule.weights)
    row.band = rule.band(row.score)
    row.reasons = reasons
    row.facts = {
        "scheduled_minutes": scheduled, "measured_minutes": measured, "present_minutes": present, "late_minutes": late,
        "early_exit_minutes": early, "break_minutes": breaks, "break_allowance_minutes": shift.break_allowance_minutes,
        "camera_minutes": camera_minutes, "working_minutes": working, "idle_minutes": idle,
        "good_minutes": good, "bad_minutes": bad, "tasks_due": len(due), "tasks_on_time": len(on_time),
    }
    row.camera_coverage = _pct(min(camera_minutes, measured), measured)
    row.is_final = final
    row.rule_id = rule.id
    row.computed_at = now


def _done_at(task: Task) -> datetime | None:
    times = [t for t in (task.submitted_at, task.completed_at) if t is not None]
    return min(times) if times else None


def ensure(db: Session, employees: list[Employee], start: date, end: date, *, now: datetime | None = None) -> list[DailyScore]:
    """`_ensure`, once more if a request running at the same time saved the same new score first."""
    try:
        return _ensure(db, employees, start, end, now=now)
    except IntegrityError:
        db.rollback()
        return _ensure(db, employees, start, end, now=now)


def _ensure(db: Session, employees: list[Employee], start: date, end: date, *, now: datetime | None = None) -> list[DailyScore]:
    """Scores for the range, computing what is missing or still live. Future days are never scored; a score on a day
    that is no longer a working day for the employee (leave approved later, a new holiday) is removed."""
    now = now or att.utcnow()
    today = att.today_local()
    end = min(end, today)
    if not employees or start > end:
        return []
    rules = Rules(db)
    ids = [e.id for e in employees]
    holidays = att.holidays_between(db, start, end)
    leave = att.approved_leave_days(db, ids, start, end)
    stored: dict = defaultdict(dict)
    for s in db.scalars(select(DailyScore).where(DailyScore.employee_id.in_(ids), DailyScore.work_date >= start, DailyScore.work_date <= end)):
        stored[s.work_date][s.employee_id] = s
    day = start
    while day <= end:
        have = stored[day]
        scored = [e for e in employees if scorable(e, day, holidays, leave)]
        keep = {e.id for e in scored}
        for employee_id in [k for k in have if k not in keep]:
            db.delete(have.pop(employee_id))
        stale = [
            e for e in scored
            if e.id not in have or (not have[e.id].is_final and (now - have[e.id].computed_at).total_seconds() >= LIVE_SECONDS)
        ]
        if stale:
            have.update(compute_day(db, stale, day, rules.on(day), now))
        day += timedelta(days=1)
    db.commit()
    return [s for d in sorted(stored) for s in stored[d].values()]


def recalculate(db: Session, employees: list[Employee], start: date, end: date) -> int:
    """SCOR-02: re-scores a range with the rule valid on each day. Returns the number of scores written."""
    rules, today, count = Rules(db), att.today_local(), 0
    day = start
    while day <= min(end, today):
        count += len(compute_day(db, employees, day, rules.on(day)))
        day += timedelta(days=1)
    db.commit()
    return count


def set_weights_from_today(db: Session, weights: dict[str, int], user_id) -> None:
    """The settings centre changed the weights: a rule from today with the current bands and limits."""
    today = att.today_local()
    current = Rules(db).on(today)
    row = db.scalar(select(ScoreRule).where(ScoreRule.effective_from == today))
    if row is None:
        row = ScoreRule(effective_from=today, band_excellent=current.band_excellent, band_good=current.band_good,
                        band_needs_improvement=current.band_needs_improvement, low_performer_below=current.low_performer_below,
                        goal_score=current.goal_score)
        db.add(row)
    row.weight_attendance, row.weight_active = weights["attendance"], weights["active"]
    row.weight_posture, row.weight_tasks = weights["posture"], weights["tasks"]
    row.created_by_id = user_id
    db.flush()
