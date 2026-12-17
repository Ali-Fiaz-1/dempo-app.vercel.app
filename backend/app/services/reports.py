"""The reports hub (Part 4.3, REPT-01 to REPT-05).

Each report is built from the employees the signed-in user may see (the route passes them in), for a date range. The same
table feeds the screen and the CSV, Excel and PDF files, so exported totals match the screen (REPT-02).
"""

from collections import Counter, defaultdict
from datetime import date, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Attendance, Camera, Employee, PostureEvent, Task
from app.services import agent, scoring
from app.services import attendance_service as att
from app.services.export import Table

KEYS = ("employee", "attendance", "performance", "branches", "tasks", "posture", "posture_log")
TITLES = {
    "employee": "Employee report", "attendance": "Attendance report", "performance": "Performance report",
    "branches": "Branch comparison", "tasks": "Task report", "posture": "Posture report", "posture_log": "Posture event log",
}
LOG_LIMIT = 5000


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "–"


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values) + 1e-9, 1) if values else None


def build(db: Session, key: str, employees: list[Employee], start: date, end: date, *, scope_label: str,
          employee_id=None, kind: str | None = None) -> Table:
    subtitle = f"{scope_label} · {start.strftime('%d %b %Y')} to {end.strftime('%d %b %Y')}"
    employees = sorted(employees, key=lambda e: e.full_name)
    if employee_id:
        employees = [e for e in employees if e.id == employee_id]
    builder = {
        "employee": _employee, "attendance": _attendance, "performance": _performance, "branches": _branches,
        "tasks": _tasks, "posture": _posture, "posture_log": _posture_log,
    }[key]
    table = builder(db, employees, start, end, kind)
    table.title, table.subtitle = TITLES[key], subtitle
    return table


def _local(value) -> str:
    return att.to_local(value).strftime("%Y-%m-%d %H:%M") if value else ""


def _window(start: date, end: date):
    return att.at_local(start, time(0, 0)), att.at_local(end, time(23, 59, 59))


def _records(db, employees, start, end) -> dict:
    out = defaultdict(list)
    for a in db.scalars(select(Attendance).where(Attendance.employee_id.in_([e.id for e in employees]),
                                                 Attendance.work_date >= start, Attendance.work_date <= end).order_by(Attendance.work_date)).unique():
        out[a.employee_id].append(a)
    return out


def _scores(db, employees, start, end) -> dict:
    out = defaultdict(list)
    for s in scoring.ensure(db, employees, start, min(end, att.today_local())):
        out[s.employee_id].append(s)
    return out


# ---------------------------------------------------------------- the reports


def _employee(db, employees, start, end, kind) -> Table:
    recs, scores = _records(db, employees, start, end), _scores(db, employees, start, end)
    lo, hi = _window(start, end)
    tasks = defaultdict(list)
    for t in db.scalars(select(Task).where(Task.assignee_id.in_([e.id for e in employees]), Task.due_at >= lo, Task.due_at <= hi)).unique():
        tasks[t.assignee_id].append(t)
    rows = []
    for e in employees:
        r, s, t = recs[e.id], scores[e.id], tasks[e.id]
        rows.append([e.employee_code, e.full_name, e.branch.name, e.department.name if e.department else "", e.position or "",
                     sum(1 for a in r if a.status in ("present", "late")), sum(1 for a in r if a.late_minutes > 0), sum(1 for a in r if a.status == "absent"),
                     _avg([x.score for x in s]) if s else "–", len(t), sum(1 for x in t if x.status == "done")])
    return Table("", "", ["Code", "Employee", "Branch", "Department", "Position", "Days present", "Late days", "Absent days", "Average score",
                          "Tasks due", "Tasks done"], rows,
                 summary=f"{len(rows)} employees in this report.")


def _attendance(db, employees, start, end, kind) -> Table:
    recs = _records(db, employees, start, end)
    rows, late, minutes = [], 0, 0
    for e in employees:
        for a in recs[e.id]:
            rows.append([a.work_date.isoformat(), e.employee_code, e.full_name, e.branch.name, att.local_hhmm(a.check_in_at) or "",
                         att.local_hhmm(a.check_out_at) or "", a.status, a.late_minutes, a.early_exit_minutes, a.present_minutes,
                         a.break_minutes, a.check_in_source or ""])
            late += 1 if a.late_minutes > 0 else 0
            minutes += a.present_minutes
    rows.sort(key=lambda r: (r[0], r[2]))
    return Table("", "", ["Date", "Code", "Employee", "Branch", "Check-in", "Check-out", "Status", "Late (min)", "Early exit (min)",
                          "Present (min)", "Break (min)", "Source"], rows,
                 summary=f"{len(rows)} records, {late} late arrivals, {minutes / 60:.1f} hours present.")


def _part(rows, name):
    return _avg([getattr(x, name) for x in rows if getattr(x, name) is not None])


def _performance(db, employees, start, end, kind) -> Table:
    scores = _scores(db, employees, start, end)
    rules = scoring.Rules(db).on(min(end, att.today_local()))
    rows, avgs, late = [], [], 0
    for e in employees:
        s = scores[e.id]
        if not s:
            continue
        avg = _avg([x.score for x in s])
        avgs.append((e.full_name, avg, len(s)))
        pred = agent.predict([(x.work_date, x.score) for x in s])

        rows.append([e.employee_code, e.full_name, e.branch.name, len(s), avg, rules.band(avg),
                     *(_part(s, n) for n in ("attendance", "active", "posture", "tasks")), min(x.score for x in s), max(x.score for x in s),
                     (pred["label"] or "not enough data").capitalize() if pred["enough_data"] else "Not enough data",
                     pred["expected"] if pred["enough_data"] else "–"])
    rows.sort(key=lambda r: -r[4])
    facts = {"people": len(rows), "days": sum(r[3] for r in rows), "average": _avg([a for _, a, _ in avgs]),
             "best": (rows[0][1], rows[0][4]) if rows else None, "worst": (rows[-1][1], rows[-1][4]) if rows else None,
             "low": sum(1 for r in rows if r[4] < rules.low_performer_below)}
    late = sum(1 for e in employees for a in _records(db, [e], start, end)[e.id] if a.late_minutes > 0)
    facts["late"] = late
    return Table("", "", ["Code", "Employee", "Branch", "Days scored", "Average", "Band", "Attendance", "Active time", "Posture", "Tasks",
                          "Lowest day", "Highest day", "Trend", "Expected in 7 days"], rows, summary=agent.summarise("Performance", facts))


def _branches(db, employees, start, end, kind) -> Table:
    scores = _scores(db, employees, start, end)
    by = defaultdict(list)
    for e in employees:
        by[e.branch.name].append(e)
    rows, every = [], []
    for name, people in sorted(by.items()):
        vals = [x.score for e in people for x in scores[e.id]]
        every += vals
        ranked = sorted(((_avg([x.score for x in scores[e.id]]), e.full_name) for e in people if scores[e.id]), reverse=True)
        rows.append([name, len(people), len(vals), _avg(vals) if vals else "–", ranked[0][1] if ranked else "–",
                     ranked[-1][1] if ranked else "–"])
    company = _avg(every)
    facts = {"people": len(employees), "days": len(every), "average": company}
    if rows:
        best = max((r for r in rows if r[3] != "–"), key=lambda r: r[3], default=None)
        facts["best"] = (best[0], best[3]) if best else None
    return Table("", "", ["Branch", "Employees", "Scored days", "Average score", "Top employee", "Lowest employee"], rows,
                 summary=agent.summarise("Branches", facts), totals={"company_average": company})


def _tasks(db, employees, start, end, kind) -> Table:
    lo, hi = _window(start, end)
    names = {e.id: e for e in employees}
    rows, done, overdue = [], 0, 0
    for t in db.scalars(select(Task).where(Task.assignee_id.in_(list(names)), Task.due_at >= lo, Task.due_at <= hi).order_by(Task.due_at)).unique():
        e = names[t.assignee_id]
        late = t.status != "done" and t.due_at < att.utcnow()
        on_time = "" if t.status != "done" else ("yes" if t.submitted_at and t.submitted_at <= t.due_at else "no")
        done += t.status == "done"
        overdue += late
        rows.append([t.title, e.employee_code, e.full_name, e.branch.name, t.priority, t.status, _local(t.due_at), _local(t.submitted_at),
                     _local(t.completed_at), on_time, "yes" if late else ""])
    return Table("", "", ["Task", "Code", "Assignee", "Branch", "Priority", "Status", "Due", "Submitted", "Approved", "On time", "Overdue"], rows,
                 summary=f"{len(rows)} tasks, {done} done, {overdue} overdue.")


def _posture(db, employees, start, end, kind) -> Table:
    lo, hi = _window(start, end)
    names = {e.id: e for e in employees}
    posture, activity = defaultdict(Counter), defaultdict(Counter)
    for employee_id, p, a, n in db.execute(
        select(PostureEvent.employee_id, PostureEvent.posture, PostureEvent.activity, func.count())
        .where(PostureEvent.kind == "minute", PostureEvent.employee_id.in_(list(names)), PostureEvent.captured_at >= lo,
               PostureEvent.captured_at <= hi).group_by(PostureEvent.employee_id, PostureEvent.posture, PostureEvent.activity)
    ):
        posture[employee_id][p] += n
        activity[employee_id][a or "unknown"] += n
    rows = []
    for e in employees:
        p, a = posture[e.id], activity[e.id]
        total = sum(p.values())
        if not total:
            continue
        rows.append([e.employee_code, e.full_name, e.branch.name, total, _pct(p["good"], total), _pct(p["bad"], total), _pct(p["uncertain"], total),
                     a["working"], a["idle"] + a["inactive"], a["absent"]])
    bad = sum(posture[k]["bad"] for k in posture)
    all_minutes = sum(sum(c.values()) for c in posture.values())
    return Table("", "", ["Code", "Employee", "Branch", "Minutes seen", "Good", "Bad", "Uncertain", "Working (min)", "Idle (min)", "Absent (min)"], rows,
                 summary=f"{len(rows)} employees, {all_minutes} minutes, bad posture {_pct(bad, all_minutes)}.")


def _posture_log(db, employees, start, end, kind) -> Table:
    lo, hi = _window(start, end)
    names = {e.id: e for e in employees}
    query = (select(PostureEvent, Camera.name).join(Camera, Camera.id == PostureEvent.camera_id)
             .where(PostureEvent.employee_id.in_(list(names)), PostureEvent.captured_at >= lo, PostureEvent.captured_at <= hi)
             .order_by(PostureEvent.captured_at.desc()).limit(LOG_LIMIT + 1))
    if kind in ("change", "minute"):
        query = query.where(PostureEvent.kind == kind)
    rows = []
    for ev, camera in db.execute(query):
        e = names[ev.employee_id]
        rows.append([_local(ev.captured_at), e.employee_code, e.full_name, camera, ev.kind, ev.posture, ev.activity or "", round(ev.confidence, 2),
                     ", ".join(ev.reasons or [])])
    cut = len(rows) > LOG_LIMIT
    rows = rows[:LOG_LIMIT]
    return Table("", "", ["Time", "Code", "Employee", "Camera", "Kind", "Posture", "Activity", "Confidence", "Reasons"], rows,
                 summary=f"{len(rows)} events" + (f" (the newest {LOG_LIMIT}; narrow the dates to see older ones)." if cut else "."))
