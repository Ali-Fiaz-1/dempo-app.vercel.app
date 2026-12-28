"""Part 4.3: reports hub and exports, suggestion rules, prediction and webhooks."""

import io
from datetime import timedelta

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app.models import Attendance, Camera, CameraStatusChange, DailyScore, Employee, Suggestion, Task, Webhook
from app.services import agent
from app.services import attendance_service as att
from app.services import webhooks as hooks
from tests.helpers import API

TODAY = "2026-12-16"  # a Wednesday
WEIGHTS = {"attendance": 25, "active": 35, "posture": 15, "tasks": 25}


@pytest.fixture()
def db(db_session):
    with db_session() as session:
        yield session


@pytest.fixture()
def hira(db):
    return db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))


def seed_scores(db, hira, scores, *, late=False):
    """One score per working day ending on TODAY (Sunday is the weekly off in Lahore)."""
    day, values = att.today_local(), list(scores)
    days = []
    while len(days) < len(values):
        if day.weekday() != 6:
            days.append(day)
        day -= timedelta(days=1)
    for d, score in zip(sorted(days), values, strict=True):
        db.add(DailyScore(employee_id=hira.id, branch_id=hira.branch_id, work_date=d, score=score, band="good", weights=WEIGHTS,
                          reasons=[], facts={}, is_final=True, computed_at=att.utcnow()))
        db.add(Attendance(employee_id=hira.id, work_date=d, status="late" if late else "present", late_minutes=15 if late else 0, present_minutes=480))
    db.commit()


@pytest.fixture(autouse=True)
def today(clock):
    clock.set(f"{TODAY} 20:00")


def test_the_prediction_is_the_linear_trend_and_needs_seven_days():
    from datetime import date

    rising = [(date(2026, 12, 1) + timedelta(days=i), 50.0 + 2 * i) for i in range(10)]
    p = agent.predict(rising)
    assert p["label"] == "improving" and p["expected"] == pytest.approx(50 + 2 * (9 + 7), abs=0.1)  # the independent calculation
    falling = [(d, 90.0 - 3 * i) for i, (d, _) in enumerate(rising)]
    assert agent.predict(falling)["label"] == "declining" and agent.predict(falling)["fall_over_window"] == pytest.approx(27, abs=0.1)
    assert agent.predict([(d, 70.0) for d, _ in rising])["label"] == "stable"
    short = agent.predict(rising[:6])
    assert not short["enough_data"] and short["label"] is None and short["expected"] is None


def test_every_report_loads_and_exports_the_same_numbers(client, admin, db, hira):
    seed_scores(db, hira, [80, 82, 84, 86, 88, 90, 92])
    db.add(Task(title="Prepare the weekly sheet", assignee_id=hira.id, branch_id=hira.branch_id, status="todo", priority="high",
                due_at=att.utcnow() - timedelta(days=1)))
    db.commit()
    params = {"start": "2026-12-09", "end": TODAY}  # exactly the 7 seeded working days
    shown = {}
    for key in ("employee", "attendance", "performance", "branches", "tasks", "posture", "posture_log"):
        r = client.get(f"{API}/reports/{key}", params=params, headers=admin)
        assert r.status_code == 200, (key, r.text)
        body = r.json()
        assert body["title"] and body["columns"] and "2026" in body["subtitle"]
        shown[key] = body
    perf = shown["performance"]
    row = next(r for r in perf["rows"] if r[1] == "Hira Javed")
    assert row[3] == 7 and row[4] == 86.0 and row[12] == "Improving"
    assert "Hira Javed" in perf["summary"] and len(perf["summary"].split()) <= 150
    assert any(r[0] == "Prepare the weekly sheet" and r[10] == "yes" for r in shown["tasks"]["rows"])

    for key in ("performance", "attendance"):
        csv_text = client.get(f"{API}/reports/{key}/export", params={**params, "format": "csv"}, headers=admin).content.decode("utf-8-sig")
        assert len(csv_text.strip().splitlines()) == len(shown[key]["rows"]) + 1
    xlsx = client.get(f"{API}/reports/performance/export", params={**params, "format": "xlsx"}, headers=admin)
    assert xlsx.headers["content-type"].startswith("application/vnd.openxmlformats")
    sheet = load_workbook(io.BytesIO(xlsx.content)).active
    assert sheet.max_row == len(perf["rows"]) + 4 and sheet["B5"].value is not None
    pdf = client.get(f"{API}/reports/performance/export", params={**params, "format": "pdf"}, headers=admin)
    assert pdf.content.startswith(b"%PDF") and "attachment" in pdf.headers["content-disposition"]


def test_who_sees_what_in_the_reports(client, admin, manager_khi, manager_lhr, employee, db, hira):
    seed_scores(db, hira, [80, 80, 80])
    params = {"start": "2026-12-01", "end": TODAY}
    assert not any(r[1] == "Hira Javed" for r in client.get(f"{API}/reports/attendance", params=params, headers=manager_khi).json()["rows"])
    assert any(r[2] == "Hira Javed" for r in client.get(f"{API}/reports/attendance", params=params, headers=manager_lhr).json()["rows"])
    mine = client.get(f"{API}/reports/attendance", params=params, headers=employee).json()["rows"]
    assert mine and {r[2] for r in mine} == {"Hira Javed"}
    lahore = next(b for b in client.get(f"{API}/branches", headers=admin).json() if "Lahore" in b["name"])["id"]
    assert client.get(f"{API}/reports/employee", params={**params, "branch_id": lahore}, headers=manager_khi).status_code == 403
    assert client.get(f"{API}/reports/attendance", params={"start": "2026-01-01", "end": TODAY}, headers=admin).status_code == 422


def test_suggestion_rules_fire_once_with_evidence_and_can_be_decided(client, admin, manager_lhr, manager_khi, db, hira):
    seed_scores(db, hira, [90] * 9 + [75, 80, 60, 55, 50, 70, 40, 42, 41], late=True)  # the 3-week window is all seeded; falling, low 3 days in a row
    cam = db.scalar(select(Camera).where(Camera.branch_id == hira.branch_id))
    for i in range(3):
        db.add(CameraStatusChange(camera_id=cam.id, status="offline", previous_status="online", changed_at=att.utcnow() - timedelta(days=i)))
    for i in range(3):
        db.add(Task(title=f"Late task {i}", assignee_id=hira.id, branch_id=hira.branch_id, status="todo", priority="medium",
                    due_at=att.utcnow() - timedelta(days=2 + i)))
    db.commit()
    assert client.post(f"{API}/suggestions/run", headers=manager_lhr).json()["created"] >= 4
    items = client.get(f"{API}/suggestions", params={"size": 100}, headers=manager_lhr).json()["items"]
    rules = {s["rule"] for s in items if s["employee_name"] in ("Hira Javed", None)}
    assert {1, 2, 3, 6, 10} <= rules
    two = next(s for s in items if s["rule"] == 2 and s["employee_name"] == "Hira Javed")
    assert two["priority"] == "high" and two["action"] == "Hold a one-to-one conversation." and two["employee_name"] == "Hira Javed"
    assert any("41" in line for line in two["evidence"])
    assert client.post(f"{API}/suggestions/run", headers=manager_lhr).json()["created"] == 0  # once per rule, subject and week

    assert client.get(f"{API}/suggestions", headers=manager_khi).json()["items"] == []
    assert client.post(f"{API}/suggestions/{two['id']}/status", json={"status": "done"}, headers=manager_khi).status_code == 404
    r = client.post(f"{API}/suggestions/{two['id']}/status", json={"status": "accepted", "note": "Talk on Monday"}, headers=manager_lhr).json()
    assert r["status"] == "accepted" and r["note"] == "Talk on Monday"
    r = client.post(f"{API}/suggestions/{two['id']}/status", json={"status": "done", "note": "Talked, plan agreed"}, headers=manager_lhr).json()
    assert [h["status"] for h in r["history"]] == ["accepted", "done"] and r["history"][0]["by"]
    assert client.get(f"{API}/suggestions", params={"status": "done"}, headers=admin).json()["total"] == 1
    assert client.get(f"{API}/suggestions", headers=manager_lhr).json()["new"] == len(items) - 1  # all fit on one page of 100


def test_high_bad_posture_and_the_best_of_the_week_are_suggested(client, manager_lhr, db, hira):
    seed_scores(db, hira, [90, 91, 92, 93])
    other = db.scalar(select(Employee).where(Employee.branch_id == hira.branch_id, Employee.id != hira.id, Employee.status == "active"))
    if other is not None and other.shift_id is not None:
        seed_scores(db, other, [60, 61, 62, 63])
    cam = db.scalar(select(Camera).where(Camera.branch_id == hira.branch_id))
    from app.models import PostureEvent

    for m in range(60):
        db.add(PostureEvent(employee_id=hira.id, camera_id=cam.id, kind="minute", posture="bad" if m < 30 else "good", activity="working",
                            confidence=0.9, reasons=[], captured_at=att.utcnow() - timedelta(minutes=m)))
    db.commit()
    client.post(f"{API}/suggestions/run", headers=manager_lhr)
    found = {s["rule"]: s for s in client.get(f"{API}/suggestions", params={"size": 100}, headers=manager_lhr).json()["items"]}
    assert 4 in found and "50%" in found[4]["title"]
    if other is not None and other.shift_id is not None:
        assert 9 in found and found[9]["employee_name"] == "Hira Javed"


def test_prediction_endpoints(client, manager_lhr, employee, db, hira):
    seed_scores(db, hira, [70, 72, 74, 76, 78, 80, 82, 84])
    mine = client.get(f"{API}/suggestions/prediction/me", headers=employee).json()
    assert mine["enough_data"] and mine["label"] == "improving" and mine["expected"] > 84
    assert client.get(f"{API}/suggestions/prediction/{hira.id}", headers=manager_lhr).status_code == 200
    assert client.get(f"{API}/suggestions", headers=employee).status_code == 403


def test_webhooks_are_signed_and_never_break_an_alert(client, admin, manager_lhr, db, hira, monkeypatch):
    assert client.post(f"{API}/webhooks", json={"name": "x", "url": "http://example.com/h", "events": ["alert"]}, headers=admin).status_code == 422
    assert client.post(f"{API}/webhooks", json={"name": "x", "url": "https://127.0.0.1/h", "events": ["alert"]}, headers=admin).status_code == 422
    monkeypatch.setattr(hooks, "check_url", lambda url: None)
    created = client.post(f"{API}/webhooks", json={"name": "Chat", "url": "https://hooks.example.com/dempo", "events": ["alert", "suggestion"]}, headers=admin)
    assert created.status_code == 201
    secret = created.json()["secret"]
    assert secret and client.get(f"{API}/webhooks", headers=admin).json()[0]["secret"] is None
    assert client.get(f"{API}/webhooks", headers=manager_lhr).status_code == 403

    calls = []

    class Reply:
        status_code = 200

    def fake_post(url, content, headers, **kwargs):
        calls.append((url, content, headers))
        return Reply()

    monkeypatch.setattr(hooks.httpx, "post", fake_post)
    from app.services import alerts

    alerts.raise_alert(db, kind="late", severity="low", title="Hira Javed arrived late", recipients=alerts.admins(db), employee=hira)
    db.commit()
    assert len(calls) == 1
    url, body, headers = calls[0]
    assert url == "https://hooks.example.com/dempo" and headers["X-DEMPO-Event"] == "alert"
    assert headers["X-DEMPO-Signature"] == hooks.sign(secret, body)
    assert b"Hira Javed arrived late" in body
    assert db.scalar(select(Webhook)).last_status == "HTTP 200"

    def broken(*a, **k):
        raise TimeoutError("receiver is down")

    monkeypatch.setattr(hooks.httpx, "post", broken)
    alerts.raise_alert(db, kind="overwork", severity="medium", title="Hira Javed is working late", recipients=alerts.admins(db), employee=hira)
    db.commit()  # the alert is still saved
    assert db.scalar(select(Webhook)).last_status == "Failed: TimeoutError"
    assert db.scalar(select(Suggestion)) is None

    hook_id = client.get(f"{API}/webhooks", headers=admin).json()[0]["id"]
    assert client.post(f"{API}/webhooks/{hook_id}/test", headers=admin).json()["last_status"] == "Failed: TimeoutError"
    assert client.delete(f"{API}/webhooks/{hook_id}", headers=admin).status_code == 204


def test_timesheet_counts_days_hours_and_overtime(client, admin, db, hira):
    shift = hira.shift
    assert shift is not None
    day = att.today_local() - timedelta(days=1)  # Tuesday 15 Dec
    s_start, s_end = att.at_local(day, shift.start_time), att.at_local(day, shift.end_time)
    # in 30 min early, out 90 min after the end, with 20 break minutes
    rec = Attendance(employee_id=hira.id, work_date=day, check_in_at=s_start - timedelta(minutes=30), check_out_at=s_end + timedelta(minutes=90),
                     check_in_source="manual", break_minutes=20)
    att.apply_times(rec, shift)
    db.add(rec)
    db.commit()
    shift_minutes = att.minutes_between(s_start, s_end)
    params = {"start": day.isoformat(), "end": day.isoformat(), "employee_id": str(hira.id)}
    body = client.get(f"{API}/reports/timesheet", params=params, headers=admin).json()
    row = body["rows"][0]
    cols = body["columns"]
    get = lambda name: row[cols.index(name)]  # noqa: E731
    assert get("Days to work") == 1 and get("Days present") == 1 and get("Absent days") == 0
    assert get("Hours worked") == round((shift_minutes + 30 + 90 - 20) / 60, 2)
    assert get("Overtime (hours)") == 2.0  # 30 min before + 90 min after
    # the export has the same rows
    csv_text = client.get(f"{API}/reports/timesheet/export", params={**params, "format": "csv"}, headers=admin).content.decode("utf-8-sig")
    assert len(csv_text.strip().splitlines()) == 2


# ---------------------------------------------------------------- speed: pages must not ask the database once per day or per person
def test_common_pages_stay_within_a_query_budget(client, admin, employee):
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    from tests.helpers import API

    count = [0]

    def seen(*_args):
        count[0] += 1

    for path, who in (("/reports/performance", admin), ("/dashboard/me", employee), ("/scores/me", employee)):
        client.get(f"{API}{path}", headers=who)  # the first view may still be calculating scores
    event.listen(Engine, "before_cursor_execute", seen)
    try:
        for path, who, budget in (("/reports/performance", admin, 60), ("/dashboard/me", employee, 30), ("/scores/me", employee, 15)):
            count[0] = 0
            assert client.get(f"{API}{path}", headers=who).status_code == 200
            assert count[0] <= budget, f"{path} now needs {count[0]} queries"
    finally:
        event.remove(Engine, "before_cursor_execute", seen)
