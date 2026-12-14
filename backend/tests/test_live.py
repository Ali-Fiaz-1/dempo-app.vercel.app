"""DASH-04 live status board; DASH-02 employee dashboard; DASH-03 HR dashboard."""

from datetime import datetime

from sqlalchemy import select

from app.models import Camera, Employee, PostureEvent
from app.services import attendance_service as att
from tests.helpers import API

LIVE = f"{API}/live/status"


def row(client, headers, name="Hira Javed"):
    return next((r for r in client.get(LIVE, headers=headers).json()["rows"] if r["full_name"] == name), None)


def add_event(db_session, local_time: str, activity: str, posture: str = "good", email: str = "employee@dempo.test"):
    with db_session() as db:
        employee = db.scalar(select(Employee).where(Employee.email == email))
        camera = db.scalar(select(Camera).where(Camera.branch_id == employee.branch_id))
        db.add(PostureEvent(employee_id=employee.id, camera_id=camera.id, kind="change", posture=posture, activity=activity,
                            confidence=0.9, reasons=[], captured_at=att.to_utc(datetime.fromisoformat(local_time))))
        db.commit()


def test_states_from_attendance(client, manager_lhr, employee, clock):
    clock.set("2026-12-16 09:05")
    board = client.get(LIVE, headers=manager_lhr).json()
    assert board["refresh_seconds"] == 10 and board["generated_at"].endswith("Z")
    assert row(client, manager_lhr)["state"] == "not_started"
    clock.set("2026-12-16 09:30")
    assert row(client, manager_lhr)["state"] == "absent"
    client.post(f"{API}/attendance/check-in", json={"presence_confirmed": True}, headers=employee)
    present = row(client, manager_lhr)
    assert present["state"] == "present" and present["source"] == "attendance" and present["check_in_local"] == "09:30"
    clock.set("2026-12-16 18:00")
    client.post(f"{API}/attendance/check-out", headers=employee)
    assert row(client, manager_lhr)["state"] == "checked_out"
    clock.set("2026-12-20 10:00")  # Sunday
    assert row(client, manager_lhr)["state"] == "off"


def test_camera_state_wins_while_recent(client, manager_lhr, employee, db_session, clock):
    clock.set("2026-12-16 10:00")
    client.post(f"{API}/attendance/check-in", json={"presence_confirmed": True}, headers=employee)
    add_event(db_session, "2026-12-16 09:50", "working")
    add_event(db_session, "2026-12-16 09:55", "idle", posture="bad")
    add_event(db_session, "2026-12-16 09:58", "idle", posture="bad")
    live = row(client, manager_lhr)
    assert live["state"] == "idle" and live["source"] == "camera" and live["posture"] == "bad"
    assert live["since"] == att.to_utc(datetime(2026, 12, 16, 9, 55)).isoformat() + "Z"
    totals = client.get(LIVE, headers=manager_lhr).json()["totals"]
    assert totals["idle"] == 1 and totals["employees"] >= 8
    assert [r["full_name"] for r in client.get(f"{LIVE}?state=idle", headers=manager_lhr).json()["rows"]] == ["Hira Javed"]

    clock.set("2026-12-16 10:10")  # the last AI result is 12 minutes old: attendance decides again
    stale = row(client, manager_lhr)
    assert stale["state"] == "present" and stale["posture"] is None and stale["last_seen_at"]


def test_scope_and_permissions(client, manager_khi, employee, hr, admin, clock):
    clock.set("2026-12-16 10:00")
    assert row(client, manager_khi) is None  # Lahore employee not on the Karachi board
    own = client.get(LIVE, headers=employee).json()["rows"]
    assert [r["full_name"] for r in own] == ["Hira Javed"]  # monitoring.self: only my own row
    assert client.get(LIVE, headers=hr).status_code == 403
    assert {r["branch_name"] for r in client.get(LIVE, headers=admin).json()["rows"]} >= {"Lahore Head Office"}


def test_on_leave(client, manager_lhr, employee, clock):
    clock.set("2026-12-15 12:00")
    leave = client.post(f"{API}/leave/requests", json={"leave_type": "sick", "start_date": "2026-12-16", "end_date": "2026-12-16"}, headers=employee).json()
    client.post(f"{API}/leave/requests/{leave['id']}/approve", json={}, headers=manager_lhr)
    clock.set("2026-12-16 11:00")
    assert row(client, manager_lhr)["state"] == "on_leave"


# ------------------------------------------------------------------ dashboards


def test_employee_dashboard(client, admin, manager_lhr, employee, hr, clock):
    clock.set("2026-12-16 09:25")
    hira = next(e for e in client.get(f"{API}/employees?search=employee@dempo.test", headers=admin).json()["items"])
    client.post(f"{API}/tasks", json={"title": "Task A", "assignee_id": hira["id"], "due_at": "2026-12-17T18:00"}, headers=manager_lhr)
    client.post(f"{API}/announcements", json={"title": "Welcome", "body": "Hello"}, headers=hr)
    client.post(f"{API}/attendance/check-in", json={"presence_confirmed": True}, headers=employee)

    me = client.get(f"{API}/dashboard/me", headers=employee).json()
    assert me["full_name"] == "Hira Javed" and me["month"] == "2026-12"
    assert me["today"] == {"date": "2026-12-16", "day_type": "working", "status": "late", "check_in_local": "09:25",
                           "check_out_local": None, "late_minutes": 25}
    assert me["tasks"]["total"] == 1 and [t["title"] for t in me["upcoming_tasks"]] == ["Task A"]
    assert [a["title"] for a in me["announcements"]] == ["Welcome"] and me["unread_notifications"] >= 2
    assert {b["leave_type"] for b in me["leave_balances"]} == {"annual", "sick", "casual"} and me["efficiency_score"] is None
    assert me["attendance_totals"]["late"] == 1


def test_hr_dashboard(client, employee, hr, manager_lhr, manager_khi, clock):
    clock.set("2026-12-15 12:00")
    client.post(f"{API}/leave/requests", json={"leave_type": "annual", "start_date": "2026-12-21", "end_date": "2026-12-22"}, headers=employee)
    clock.set("2026-12-16 09:40")
    client.post(f"{API}/attendance/check-in", json={"presence_confirmed": False}, headers=employee)

    board = client.get(f"{API}/dashboard/hr", headers=hr).json()
    assert board["date"] == "2026-12-16" and board["headcount"]["total"] == 24 and board["headcount"]["inactive"] == 1
    assert board["pending_leave_requests"] == 1 and board["today"]["late"] == 1
    assert [(r["employee_name"], r["late_minutes"]) for r in board["late_arrivals"]] == [("Hira Javed", 40)]
    karachi = client.get(f"{API}/dashboard/hr", headers=manager_khi).json()
    assert karachi["pending_leave_requests"] == 0 and karachi["late_arrivals"] == []
    assert client.get(f"{API}/dashboard/hr", headers=employee).status_code == 403
