"""Part 4.1 efficiency scores (SCOR-01 to SCOR-08, Annex B.3)."""

from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.models import Attendance, AuditLog, Camera, Employee, LeaveRequest, PostureEvent, Task
from app.services import attendance_service as att
from app.services.scoring import combine
from tests.helpers import API

DAY = "2026-12-07"  # a Monday, Lahore works Mon-Sat
D = datetime.fromisoformat(DAY).date()


def test_worked_example_from_annex_b():
    weights = {"attendance": 25, "active": 35, "posture": 15, "tasks": 25}
    assert combine({"attendance": 90, "active": 80, "posture": 70, "tasks": 100}, weights) == 86.0
    # a left-out component does not lower the score: (25*90 + 35*80 + 15*70) / 75
    assert combine({"attendance": 90, "active": 80, "posture": 70, "tasks": None}, weights) == 81.3
    assert combine({"attendance": 90, "active": None, "posture": None, "tasks": None}, weights) == 90.0


@pytest.fixture()
def db(db_session):
    with db_session() as session:
        yield session


def employee_named(db, name) -> Employee:
    return db.scalar(select(Employee).where(Employee.full_name == name))


def attend(db, employee, day, start="09:00", end="18:00", breaks=0):
    record = Attendance(employee_id=employee.id, work_date=day, check_in_source="manual",
                        check_in_at=att.at_local(day, time.fromisoformat(start)),
                        check_out_at=att.at_local(day, time.fromisoformat(end)) if end else None, break_minutes=breaks)
    att.apply_times(record, employee.shift)
    db.add(record)
    db.flush()
    return record


def minutes(db, employee, day, count, *, activity="working", posture="good", start="09:30"):
    camera = db.scalar(select(Camera).where(Camera.branch_id == employee.branch_id))
    first = att.at_local(day, time.fromisoformat(start))
    for i in range(count):
        db.add(PostureEvent(employee_id=employee.id, camera_id=camera.id, kind="minute", posture=posture, activity=activity,
                            confidence=0.9, reasons=[], captured_at=first + timedelta(minutes=i)))
    db.flush()


def task(db, employee, day, due="17:00", done=None):
    due_at = att.at_local(day, time.fromisoformat(due))
    db.add(Task(title="Report", assignee_id=employee.id, branch_id=employee.branch_id, due_at=due_at,
                status="done" if done else "todo", completed_at=att.at_local(day, time.fromisoformat(done)) if done else None))
    db.flush()


@pytest.fixture()
def hira_day(db):
    """Hira: late 22 min, 518 of 540 min present, 400 working + 48 idle, 41 bad posture, 1 of 2 tasks on time."""
    hira = employee_named(db, "Hira Javed")
    attend(db, hira, D, start="09:22")
    minutes(db, hira, D, 300, start="09:30")
    minutes(db, hira, D, 59, posture="uncertain", start="14:30")
    minutes(db, hira, D, 41, posture="bad", start="16:10")
    minutes(db, hira, D, 48, activity="idle", posture="uncertain", start="12:00")
    task(db, hira, D, due="15:00", done="14:00")
    task(db, hira, D, due="16:00", done="17:30")  # late
    db.commit()
    return hira


def score_of(rows, name):
    return next(r for r in rows if r["employee_name"] == name)


def test_daily_score_breakdown_adds_up(client, clock, manager_lhr, hira_day):
    clock.set("2026-12-08 10:00")
    rows = client.get(f"{API}/scores?date={DAY}", headers=manager_lhr).json()
    s = score_of(rows, "Hira Javed")
    parts = {c["key"]: c for c in s["components"]}
    assert parts["attendance"]["value"] == 95.9  # 518 / 540
    assert parts["active"]["value"] == 87.3  # 400 / (518 - 60)
    assert parts["posture"]["value"] == 88.0  # 300 / 341, uncertain left out
    assert parts["tasks"]["value"] == 50.0
    expected = round((25 * 95.9 + 35 * 87.3 + 15 * 88.0 + 25 * 50.0) / 100, 1)
    assert s["score"] == expected == 80.2
    assert round(sum(c["points"] for c in s["components"]), 1) == s["score"]
    assert s["band"] == "good" and s["is_final"]
    assert {"late 22 min", "idle 48 min", "bad posture 41 min", "1 of 2 tasks on time"} <= set(s["reasons"])
    assert s["camera_coverage"] == 83.0  # 448 of 540 minutes


def test_no_camera_data_rebalances_weights(client, clock, admin, db):
    clock.set("2026-12-08 10:00")
    sana = employee_named(db, "Hira Javed")
    attend(db, sana, D, start="09:00", end="17:30")  # 510 of 540 = 94.4
    db.commit()
    s = score_of(client.get(f"{API}/scores?date={DAY}", headers=admin).json(), "Hira Javed")
    parts = {c["key"]: c for c in s["components"]}
    assert parts["active"]["value"] is None and not parts["active"]["included"]
    assert parts["posture"]["value"] is None and parts["tasks"]["value"] is None
    assert s["score"] == 94.4 and parts["attendance"]["points"] == 94.4
    assert s["camera_coverage"] == 0 and "no camera data: Active time and Posture left out" in s["reasons"]


def test_leave_and_absence(client, clock, admin, db, hira_day):
    clock.set("2026-12-08 10:00")
    usman = employee_named(db, "Usman Tariq")
    db.add(LeaveRequest(employee_id=usman.id, leave_type="annual", start_date=D, end_date=D, days=1, status="approved"))
    db.commit()
    rows = client.get(f"{API}/scores?date={DAY}", headers=admin).json()
    names = {r["employee_name"] for r in rows}
    assert "Usman Tariq" not in names  # leave days are not scored
    absent = [r for r in rows if r["employee_name"] not in ("Hira Javed",)]
    assert absent and all(r["score"] == 0 and "absent" in r["reasons"] for r in absent)
    # weekly off (Sunday) is not scored
    assert client.get(f"{API}/scores?date=2026-12-06", headers=admin).json() == []


def test_branch_average_and_rankings(client, clock, admin, manager_lhr, db, hira_day):
    clock.set("2026-12-08 10:00")
    rows = client.get(f"{API}/scores?date={DAY}", headers=admin).json()
    r = client.get(f"{API}/scores/rankings?period=day&date={DAY}", headers=admin).json()
    assert r["top_performer"]["employee_name"] == "Hira Javed"
    assert [x["average"] for x in r["top"]] == sorted((x["average"] for x in r["top"]), reverse=True)
    assert len(r["top"]) <= 10 and len(r["bottom"]) <= 10
    for b in r["branches"]:
        mine = [x["score"] for x in rows if x["branch_name"] == b["branch_name"]]
        assert b["average"] == round(sum(mine) / len(mine), 1)
    assert sum(r["bands"].values()) == len(rows)
    assert all(x["average"] < 70 for x in r["low_performers"])
    # the Lahore manager sees only Lahore
    lhr = client.get(f"{API}/scores/rankings?period=week&date={DAY}", headers=manager_lhr).json()
    assert {b["branch_name"] for b in lhr["branches"]} == {"Lahore"} or len(lhr["branches"]) == 1


def test_who_can_see_what(client, clock, employee, manager_khi, hr, hira_day):
    clock.set("2026-12-08 10:00")
    mine = client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee)
    assert mine.status_code == 200 and mine.json()[0]["score"] == 80.2
    assert client.get(f"{API}/scores/rankings", headers=employee).status_code == 403
    only_me = client.get(f"{API}/scores?date={DAY}", headers=employee).json()
    assert [r["employee_name"] for r in only_me] == ["Hira Javed"]
    hira_id = hira_day.id
    assert client.get(f"{API}/scores/employee/{hira_id}?start={DAY}&end={DAY}", headers=manager_khi).status_code == 404
    assert client.get(f"{API}/scores/employee/{hira_id}?start={DAY}&end={DAY}", headers=hr).status_code == 200
    goal = client.get(f"{API}/scores/me/goal?month=2026-12", headers=employee).json()
    assert goal["goal"] == 80 and goal["days_scored"] >= 1


def test_live_score_during_the_shift(client, clock, employee, db):
    hira = employee_named(db, "Hira Javed")
    attend(db, hira, D, start="09:00", end=None)
    minutes(db, hira, D, 90, start="09:00")
    task(db, hira, D, due="17:00")  # not due yet: left out
    db.commit()
    clock.set(f"{DAY} 12:00")
    s = client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee).json()[0]
    assert not s["is_final"] and s["facts"]["measured_minutes"] == 180
    assert {c["key"]: c["value"] for c in s["components"]}["attendance"] == 100.0
    assert {c["key"]: c["value"] for c in s["components"]}["tasks"] is None
    clock.set(f"{DAY} 19:01")  # 1 h after the 18:00 shift end: final, the task now counts
    s = client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee).json()[0]
    assert s["is_final"] and {c["key"]: c["value"] for c in s["components"]}["tasks"] == 0.0


def test_rules_apply_from_a_date_and_recalculate(client, clock, admin, employee, db, hira_day):
    clock.set("2026-12-08 10:00")
    before = client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee).json()[0]["score"]
    bad = {"effective_from": DAY, "weight_attendance": 50, "weight_active": 50, "weight_posture": 10, "weight_tasks": 0}
    assert client.post(f"{API}/score-rules", json=bad, headers=admin).status_code == 422
    assert client.post(f"{API}/score-rules", json=bad | {"weight_posture": 0}, headers=employee).status_code == 403
    rule = bad | {"weight_posture": 0}
    assert client.post(f"{API}/score-rules", json=rule, headers=admin).status_code == 201
    # history changes only when recalculated
    assert client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee).json()[0]["score"] == before
    done = client.post(f"{API}/scores/recalculate", json={"start": DAY, "end": DAY}, headers=admin)
    assert done.status_code == 200 and done.json()["scores"] >= 1
    after = client.get(f"{API}/scores/me?start={DAY}&end={DAY}", headers=employee).json()[0]
    assert after["score"] == round((50 * 95.9 + 50 * 87.3) / 100, 1)
    assert {c["key"]: c["included"] for c in after["components"]}["tasks"] is False
    actions = set(db.scalars(select(AuditLog.action)))
    assert {"score_rule_saved", "scores_recalculated"} <= actions
    assert client.get(f"{API}/score-rules", headers=admin).json()[0]["weight_attendance"] == 50


def test_settings_centre_weights_make_a_rule_from_today(client, clock, admin):
    clock.set("2026-12-08 10:00")
    body = {"weight_attendance": 30, "weight_active": 30, "weight_posture": 20, "weight_tasks": 20}
    assert client.patch(f"{API}/settings", json=body, headers=admin).status_code == 200
    rule = client.get(f"{API}/score-rules", headers=admin).json()[0]
    assert rule["effective_from"] == "2026-12-08" and rule["weight_posture"] == 20 and rule["band_excellent"] == 85


def test_a_score_saved_at_the_same_time_is_reused(db, clock, hira_day):
    """Two requests compute the same new score: the second one's insert fails, it rolls back and reads the saved row."""
    from app.services import scoring

    clock.set("2026-12-08 10:00")
    scoring.ensure(db, [hira_day], D, D)
    calls = {"n": 0}
    real = scoring._ensure

    def racing(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            from sqlalchemy.exc import IntegrityError

            raise IntegrityError("insert", {}, Exception("duplicate key"))
        return real(*args, **kwargs)

    scoring._ensure = racing
    try:
        rows = scoring.ensure(db, [hira_day], D, D)
    finally:
        scoring._ensure = real
    assert calls["n"] == 2 and rows[0].score == 80.2


def test_no_top_performer_when_nobody_scored(client, clock, admin):
    clock.set(f"{DAY} 10:00")  # the shift has started and nobody checked in
    r = client.get(f"{API}/scores/rankings?period=day&date={DAY}", headers=admin).json()
    assert r["top_performer"] is None and r["bands"]["low"] > 0
