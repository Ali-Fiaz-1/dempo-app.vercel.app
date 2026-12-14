"""ATND-04 hand-calculated cases, and who may call what (AUTH-04): one table for the four roles."""

from datetime import date, time

import pytest

from app.models import Attendance, Shift
from app.services import attendance_service as att
from tests.helpers import API

DAY = date(2026, 12, 16)
SHIFT = Shift(name="General", start_time=time(9, 0), end_time=time(18, 0), grace_minutes=10, break_allowance_minutes=60)


def at(hhmm: str | None):
    return att.at_local(DAY, time.fromisoformat(hhmm)) if hhmm else None


# check-in, check-out -> status, late, early exit, present minutes (shift 09:00-18:00, grace 10)
CASES = [
    ("08:55", "18:00", "present", 0, 0, 540),
    ("09:10", "18:00", "present", 0, 0, 530),  # exactly at the end of grace: not late
    ("09:11", "18:00", "late", 11, 0, 529),  # late minutes count from the shift start
    ("09:45", "17:30", "late", 45, 30, 465),
    ("08:30", "19:00", "present", 0, 0, 540),  # time outside the shift is not counted
    ("09:00", "12:00", "present", 0, 360, 180),
    ("10:00", None, "late", 60, 0, 0),  # not checked out yet
    (None, None, "absent", 0, 0, 0),
    ("09:05", "17:59", "present", 0, 1, 534),
    ("13:00", "18:30", "late", 240, 0, 300),
]


@pytest.mark.parametrize(("check_in", "check_out", "status", "late", "early", "present"), CASES)
def test_attendance_minutes_match_hand_calculation(check_in, check_out, status, late, early, present):
    record = Attendance(work_date=DAY, check_in_at=at(check_in), check_out_at=at(check_out))
    att.apply_times(record, SHIFT)
    assert (record.status, record.late_minutes, record.early_exit_minutes, record.present_minutes) == (status, late, early, present)


# path -> roles allowed (admin, hr, manager, employee); everyone else gets 403, and nobody signed in gets 401
MATRIX = {
    "/audit-logs": {"admin"},
    "/users": {"admin", "hr"},
    "/cameras": {"admin", "manager"},
    "/camera-health": {"admin", "manager"},
    "/camera-views": {"admin"},
    "/live/status": {"admin", "manager", "employee"},
    "/headcount": {"admin", "hr", "manager"},
    "/attendance/daily": {"admin", "hr", "manager"},
    "/attendance/today": {"admin", "hr", "manager", "employee"},
    "/leave/requests": {"admin", "hr", "manager", "employee"},
    "/tasks": {"admin", "hr", "manager", "employee"},
    "/tasks/stats": {"admin", "hr", "manager", "employee"},
    "/announcements": {"admin", "hr", "manager", "employee"},
    "/announcements/manage": {"admin", "hr", "manager"},
    "/notifications": {"admin", "hr", "manager", "employee"},
    "/dashboard/me": {"admin", "hr", "manager", "employee"},
    "/dashboard/hr": {"admin", "hr", "manager"},
    "/posture-events": {"admin", "manager", "employee"},
}


@pytest.mark.parametrize("path", sorted(MATRIX))
def test_permission_matrix(client, path, admin, hr, manager_lhr, employee):
    headers = {"admin": admin, "hr": hr, "manager": manager_lhr, "employee": employee}
    assert client.get(f"{API}{path}").status_code == 401
    for role, auth in headers.items():
        code = client.get(f"{API}{path}", headers=auth).status_code
        expected = 200 if role in MATRIX[path] else 403
        assert code == expected, f"{role} on {path}: {code}"
