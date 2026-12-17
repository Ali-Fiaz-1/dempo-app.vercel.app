"""Attendance correction requests: ask, approve (writes the times), reject, cancel, limits."""

from datetime import timedelta

from sqlalchemy import select

from app.models import Attendance, AuditLog, Employee, Notification
from app.services import attendance_service as att
from tests.helpers import API


def _workday():
    day = att.today_local() - timedelta(days=1)
    while day.weekday() == 6:  # Sunday is the weekly off in Lahore
        day -= timedelta(days=1)
    return day


def _ask(client, employee, day, **extra):
    body = {"work_date": str(day), "check_in_time": "09:05:00", "check_out_time": "17:30:00", "reason": "I forgot to check out", **extra}
    return client.post(f"{API}/corrections", json=body, headers=employee)


def test_request_then_approval_writes_the_times(client, employee, manager_lhr, db_session):
    day = _workday()
    r = _ask(client, employee, day)
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["status"] == "pending" and item["employee"]["full_name"] == "Hira Javed"
    # the same day cannot be asked twice while pending
    assert _ask(client, employee, day).status_code == 409
    # the manager of the branch is told
    with db_session() as db:
        assert db.scalar(select(Notification).where(Notification.kind == "correction_requested")) is not None
    # the employee cannot decide
    assert client.post(f"{API}/corrections/{item['id']}/approve", json={}, headers=employee).status_code == 403
    done = client.post(f"{API}/corrections/{item['id']}/approve", json={"comment": "ok"}, headers=manager_lhr)
    assert done.status_code == 200 and done.json()["status"] == "approved"
    with db_session() as db:
        hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
        rec = db.scalar(select(Attendance).where(Attendance.employee_id == hira.id, Attendance.work_date == day))
        assert att.local_hhmm(rec.check_in_at) == "09:05" and att.local_hhmm(rec.check_out_at) == "17:30"
        assert rec.correction_reason.startswith("Employee request:")
        assert db.scalar(select(AuditLog).where(AuditLog.action == "attendance_corrected")) is not None
        assert db.scalar(select(Notification).where(Notification.kind == "correction_approved")) is not None
    # decided requests cannot be decided again
    assert client.post(f"{API}/corrections/{item['id']}/approve", json={}, headers=manager_lhr).status_code == 409


def test_reject_needs_a_comment_and_cancel_works(client, employee, manager_lhr):
    day = _workday()
    item = _ask(client, employee, day).json()
    assert client.post(f"{API}/corrections/{item['id']}/reject", json={}, headers=manager_lhr).status_code == 422
    rejected = client.post(f"{API}/corrections/{item['id']}/reject", json={"comment": "No proof"}, headers=manager_lhr)
    assert rejected.json()["status"] == "rejected"
    item2 = _ask(client, employee, day).json()  # a new one is allowed after a decision
    assert client.post(f"{API}/corrections/{item2['id']}/cancel", headers=employee).json()["status"] == "cancelled"


def test_limits_and_bad_times(client, employee):
    today = att.today_local()
    assert _ask(client, employee, today + timedelta(days=1)).status_code == 422  # future day
    assert _ask(client, employee, today - timedelta(days=40)).status_code == 422  # too old
    assert _ask(client, employee, _workday(), check_in_time="10:00:00", check_out_time="09:00:00").status_code == 422  # out before in
    assert _ask(client, employee, _workday(), check_in_time=None, check_out_time=None).status_code == 422  # nothing asked
    assert _ask(client, employee, _workday(), reason="no").status_code == 422  # reason too short
    # only a check-out for a day with no check-in cannot work
    assert _ask(client, employee, _workday(), check_in_time=None).status_code == 422


def test_scope_of_the_list(client, employee, manager_lhr, manager_khi):
    _ask(client, employee, _workday())
    assert client.get(f"{API}/corrections", headers=manager_lhr).json()["total"] == 1
    assert client.get(f"{API}/corrections", headers=manager_khi).json()["total"] == 0
    assert client.get(f"{API}/corrections", headers=employee).json()["total"] == 1
