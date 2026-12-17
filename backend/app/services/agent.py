"""AI decision support (Part 4.3): the 11 suggestion rules of Annex B.4, the 7-day prediction and the report summary.

Everything here is rule-based and works on numbers already stored (daily scores, attendance, minute events, tasks, camera
status changes). A suggestion is written once per rule, subject and ISO week (AGNT-01). Each one has a priority, the evidence
(numbers and dates) and the recommended action. Nothing is sent to an outside service: the summary is made from a template
(AGNT-05 fallback), which is also what runs when no language-model key is set.
"""

from collections import Counter, defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Attendance, Camera, CameraStatusChange, Employee, PostureEvent, Suggestion, Task
from app.services import attendance_service as att
from app.services import scoring, webhooks

# rule number -> (priority, recommended action)  (Annex B.4)
RULES: dict[int, tuple[str, str]] = {
    1: ("medium", "Talk about the schedule or the reasons for lateness."),
    2: ("high", "Hold a one-to-one conversation."),
    3: ("high", "Review workload and support."),
    4: ("medium", "Check the workstation setup and encourage breaks."),
    5: ("low", "Clarify the break policy."),
    6: ("medium", "Rebalance work or move deadlines."),
    7: ("low", "Review the schedule around that hour."),
    8: ("medium", "Check the seat zone and the camera view."),
    9: ("low", "Recognise the employee."),
    10: ("medium", "Arrange camera or network maintenance."),
    11: ("high", "Review the branch's conditions with its manager."),
}
PREDICTION_DAYS = 14
MIN_DAYS = 7


# ---------------------------------------------------------------- prediction (AGNT-03)


def predict(points: list[tuple[date, float]]) -> dict:
    """Linear trend of the last 14 scored days. Needs at least 7. Returns the expected score 7 working days after the last point."""
    points = sorted(points)[-PREDICTION_DAYS:]
    n = len(points)
    if n < MIN_DAYS:
        return {"enough_data": False, "days": n, "needed": MIN_DAYS, "label": None, "expected": None, "slope": None, "fall_over_window": None}
    ys = [p[1] for p in points]
    mean_x, mean_y = (n - 1) / 2, sum(ys) / n
    denom = sum((i - mean_x) ** 2 for i in range(n))
    slope = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(ys)) / denom
    expected = max(0.0, min(100.0, mean_y + slope * (n - 1 + 7 - mean_x)))
    change = slope * 7  # points gained (or lost) over the next 7 working days
    label = "improving" if change >= 2 else "declining" if change <= -2 else "stable"
    return {
        "enough_data": True, "days": n, "needed": MIN_DAYS, "label": label, "expected": round(expected, 1),
        "slope": round(slope, 3), "fall_over_window": round(-slope * (n - 1), 1),
    }


# ---------------------------------------------------------------- summary (AGNT-04, template fallback)


def summarise(title: str, facts: dict) -> str:
    """A short summary (at most 150 words) written from aggregated numbers only."""
    parts = [f"{title}: {facts.get('people', 0)} employees, {facts.get('days', 0)} scored days."]
    if facts.get("average") is not None:
        parts.append(f"The average score is {facts['average']:.1f}.")
    if facts.get("best"):
        parts.append(f"Highest: {facts['best'][0]} ({facts['best'][1]:.1f}).")
    if facts.get("worst") and facts.get("people", 0) > 1:
        parts.append(f"Lowest: {facts['worst'][0]} ({facts['worst'][1]:.1f}).")
    if facts.get("low"):
        parts.append(f"{facts['low']} below the low-performer line.")
    if facts.get("late") is not None:
        parts.append(f"Late arrivals: {facts['late']}.")
    text = " ".join(parts)
    return " ".join(text.split()[:150])


# ---------------------------------------------------------------- the nightly run (AGNT-01)


def _week(day: date) -> str:
    iso = day.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


class _Run:
    def __init__(self, db: Session, employees: list[Employee], today: date, now):
        self.db, self.employees, self.today, self.now = db, employees, today, now
        self.week = _week(today)
        self.made: list[Suggestion] = []
        self.keys = {k for (k,) in db.execute(select(Suggestion.dedupe_key).where(Suggestion.dedupe_key.like(f"%:{self.week}")))}

    def add(self, rule: int, subject: str, branch_id, employee_id, title: str, evidence: list[str]) -> None:
        key = f"r{rule}:{subject}:{self.week}"
        if key in self.keys:
            return
        self.keys.add(key)
        priority, action = RULES[rule]
        row = Suggestion(rule=rule, priority=priority, title=title, evidence=evidence, action=action, employee_id=employee_id,
                         branch_id=branch_id, dedupe_key=key, status="new", history=[], created_at=self.now)
        self.db.add(row)
        self.made.append(row)


def run(db: Session, employees: list[Employee], today: date | None = None) -> list[Suggestion]:
    """Apply all 11 rules to these employees (and their branches) and store the new suggestions."""
    today = today or att.today_local()
    now = att.utcnow()
    state = _Run(db, employees, today, now)
    if not employees:
        return []
    start = today - timedelta(days=20)
    scores = scoring.ensure(db, employees, start, today)
    by_emp: dict = defaultdict(list)
    for s in sorted(scores, key=lambda s: s.work_date):
        by_emp[s.employee_id].append(s)
    rules = scoring.Rules(db)
    low_line = rules.on(today).low_performer_below
    ids = [e.id for e in employees]

    attendance: dict = defaultdict(dict)
    for a in db.scalars(select(Attendance).where(Attendance.employee_id.in_(ids), Attendance.work_date >= start, Attendance.work_date <= today)).unique():
        attendance[a.employee_id][a.work_date] = a

    _per_employee(state, by_emp, attendance, low_line)
    _tasks(state)
    _coverage_and_posture(state, by_emp)
    _branches(state, by_emp)
    _idle_hours(state)
    _cameras(state)
    db.flush()
    for row in state.made:
        webhooks.emit(db, "suggestion", {"id": str(row.id), "rule": row.rule, "priority": row.priority, "title": row.title,
                                         "evidence": row.evidence, "action": row.action, "branch_id": str(row.branch_id)})
    return state.made


def _per_employee(st: _Run, by_emp: dict, attendance: dict, low_line: float) -> None:
    for e in st.employees:
        rows = by_emp.get(e.id, [])
        if not rows:
            continue
        who = e.full_name
        last7 = rows[-7:]
        late = [r.work_date for r in last7 if (attendance[e.id].get(r.work_date) and attendance[e.id][r.work_date].late_minutes > 0)]
        if len(late) >= 3:  # 1
            st.add(1, str(e.id), e.branch_id, e.id, f"{who} was late {len(late)} times in the last {len(last7)} working days",
                   [f"Late on {', '.join(d.strftime('%d %b') for d in late)}."])
        last3 = rows[-3:]
        if len(last3) == 3 and all(r.score < low_line for r in last3) and (last3[-1].work_date - last3[0].work_date).days <= 6:  # 2
            st.add(2, str(e.id), e.branch_id, e.id, f"{who} is below the low-performer line for 3 days in a row",
                   [f"{r.work_date.strftime('%d %b')}: {r.score:.1f} (line {low_line:g})" for r in last3])
        prediction = predict([(r.work_date, r.score) for r in rows])
        if prediction["label"] == "declining" and (prediction["fall_over_window"] or 0) >= 10:  # 3
            st.add(3, str(e.id), e.branch_id, e.id, f"{who}'s score is falling",
                   [f"Trend: down {prediction['fall_over_window']:.1f} points over {prediction['days']} working days.",
                    f"Expected in 7 days: {prediction['expected']:.1f}."])
        last5 = rows[-5:]
        allowance = e.shift.break_allowance_minutes if e.shift else 60
        over = [r.work_date for r in last5 if (a := attendance[e.id].get(r.work_date)) and a.break_minutes > allowance]
        if len(over) >= 3 and len(last5) >= 5:  # 5
            st.add(5, str(e.id), e.branch_id, e.id, f"{who} went over the break allowance on {len(over)} of the last {len(last5)} days",
                   [f"Over on {', '.join(d.strftime('%d %b') for d in over)}."])
        week = [r for r in rows if r.work_date > st.today - timedelta(days=7)]
        if len(week) >= 3:
            cover = sum(r.camera_coverage for r in week) / len(week)
            if cover < 50:  # 8
                st.add(8, str(e.id), e.branch_id, e.id, f"The camera sees {who} only {cover:.0f}% of the time",
                       [f"Average camera coverage over {len(week)} days: {cover:.0f}% (limit 50%)."])


def _tasks(st: _Run) -> None:
    ids = [e.id for e in st.employees]
    overdue = defaultdict(list)
    for t in st.db.scalars(select(Task).where(Task.assignee_id.in_(ids), Task.status != "done", Task.due_at < st.now)).unique():
        overdue[t.assignee_id].append(t)
    for e in st.employees:
        tasks = overdue.get(e.id, [])
        if len(tasks) >= 3:  # 6
            st.add(6, str(e.id), e.branch_id, e.id, f"{e.full_name} has {len(tasks)} overdue tasks",
                   [f"{t.title} (due {att.to_local(t.due_at).strftime('%d %b')})" for t in sorted(tasks, key=lambda t: t.due_at)[:5]])


def _coverage_and_posture(st: _Run, by_emp: dict) -> None:
    ids = [e.id for e in st.employees]
    since = st.now - timedelta(days=5)
    counts: dict = defaultdict(Counter)
    for employee_id, posture, n in st.db.execute(
        select(PostureEvent.employee_id, PostureEvent.posture, func.count())
        .where(PostureEvent.kind == "minute", PostureEvent.employee_id.in_(ids), PostureEvent.captured_at >= since,
               PostureEvent.activity != "absent")
        .group_by(PostureEvent.employee_id, PostureEvent.posture)
    ):
        counts[employee_id][posture] = n
    for e in st.employees:
        c = counts.get(e.id)
        total = sum(c.values()) if c else 0
        if total >= 30 and c["bad"] / total > 0.30:  # 4
            st.add(4, str(e.id), e.branch_id, e.id, f"{e.full_name} spent {100 * c['bad'] / total:.0f}% of present time in bad posture",
                   [f"{c['bad']} of {total} minutes in the last 5 days (limit 30%)."])


def _branches(st: _Run, by_emp: dict) -> None:
    week_start = st.today - timedelta(days=6)
    per_emp = {}
    for e in st.employees:
        rows = [r.score for r in by_emp.get(e.id, []) if r.work_date >= week_start]
        if len(rows) >= 3:
            per_emp[e.id] = (sum(rows) / len(rows), e)
    if not per_emp:
        return
    by_branch: dict = defaultdict(list)
    for avg, e in per_emp.values():
        by_branch[e.branch_id].append((avg, e))
    for branch_id, items in by_branch.items():  # 9: highest weekly score in the branch
        avg, e = max(items, key=lambda x: (x[0], x[1].full_name))
        if avg > 0 and len(items) >= 2:
            st.add(9, str(branch_id), branch_id, e.id, f"{e.full_name} has the highest weekly score in {e.branch.name}",
                   [f"Average {avg:.1f} over the last 7 days."])
    everyone = [a for a, _ in per_emp.values()]
    company = sum(everyone) / len(everyone)
    if len(by_branch) >= 2:  # 11
        for branch_id, items in by_branch.items():
            mean = sum(a for a, _ in items) / len(items)
            if company - mean >= 10:
                st.add(11, str(branch_id), branch_id, None, f"{items[0][1].branch.name} is {company - mean:.1f} points below the company average",
                       [f"Branch average {mean:.1f}, company average {company:.1f} (last 7 days)."])


def _idle_hours(st: _Run) -> None:
    since = st.now - timedelta(days=7)
    branch_ids = {e.branch_id for e in st.employees}
    per: dict = defaultdict(lambda: defaultdict(Counter))  # branch -> day -> hour -> idle minutes
    for captured_at, branch_id in st.db.execute(
        select(PostureEvent.captured_at, Camera.branch_id).join(Camera, Camera.id == PostureEvent.camera_id)
        .where(PostureEvent.kind == "minute", PostureEvent.activity.in_(["idle", "inactive"]),
               PostureEvent.captured_at >= since, Camera.branch_id.in_(branch_ids))
    ):
        local = att.to_local(captured_at)
        per[branch_id][local.date()][local.hour] += 1
    names = {e.branch_id: e.branch.name for e in st.employees}
    for branch_id, days in per.items():
        hours: Counter = Counter()
        for counter in days.values():
            total = sum(counter.values())
            for hour, n in counter.items():
                if total >= 20 and n / total > 0.25:
                    hours[hour] += 1
        for hour, n_days in hours.items():
            if n_days >= 3:  # 7
                st.add(7, f"{branch_id}:{hour}", branch_id, None, f"Idle time in {names[branch_id]} is high around {hour:02d}:00",
                       [f"More than 25% of the branch's idle time fell in the {hour:02d}:00 hour on {n_days} of the last 7 days."])


def _cameras(st: _Run) -> None:
    since = st.now - timedelta(days=7)
    branch_ids = {e.branch_id for e in st.employees}
    rows = st.db.execute(
        select(Camera.id, Camera.name, Camera.branch_id, func.count(CameraStatusChange.id))
        .join(CameraStatusChange, CameraStatusChange.camera_id == Camera.id)
        .where(CameraStatusChange.status == "offline", CameraStatusChange.changed_at >= since, Camera.branch_id.in_(branch_ids))
        .group_by(Camera.id, Camera.name, Camera.branch_id)
    )
    for camera_id, name, branch_id, n in rows:
        if n > 2:  # 10
            st.add(10, str(camera_id), branch_id, None, f"Camera {name} went offline {n} times in 7 days",
                   [f"{n} offline events since {att.to_local(since).strftime('%d %b')} (limit 2)."])


# ---------------------------------------------------------------- status changes (AGNT-05)


def decide(row: Suggestion, status: str, note: str | None, user) -> None:
    row.status = status
    row.note = note
    row.decided_by_id = user.id
    row.decided_at = att.utcnow()
    row.history = [*row.history, {"status": status, "note": note, "by": user.full_name, "at": row.decided_at.isoformat()}]
