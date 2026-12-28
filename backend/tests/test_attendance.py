"""ATND-03 check-in/out and corrections, ATND-04 late/early minutes, ATND-07 daily summary and calendar, ATND-10 absence."""

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import Attendance
from tests.helpers import API, find_employee

# The demo shift is 09:00-18:00 (Pakistan time) with a 10 minute grace period. 2026-12-16 is a Wednesday.
CHECK_IN, CHECK_OUT = f"{API}/attendance/check-in", f"{API}/attendance/check-out"


def hira(client, headers):
    return find_employee(client, headers, "employee@dempo.test")


def manual(client, headers, employee_id, day, time_in, time_out=None, reason="Forgot to check in"):
    body = {"employee_id": employee_id, "work_date": day, "check_in_at": f"{day}T{time_in}:00", "reason": reason}
    if time_out:
        body["check_out_at"] = f"{day}T{time_out}:00"
    return client.post(f"{API}/attendance", json=body, headers=headers)


# ------------------------------------------------------------------ ATND-04: 10 hand-calculated cases

CASES = [  # check-in, check-out, status, late minutes, early-exit minutes, minutes present inside the shift
    ("08:50", "18:05", "present", 0, 0, 540),
    ("09:00", "18:00", "present", 0, 0, 540),
    ("09:10", "18:00", "present", 0, 0, 530),  # exactly at the end of the grace period is still on time
    ("09:11", "18:00", "late", 11, 0, 529),  # one minute past the grace period: late, counted from 09:00
    ("09:30", "17:30", "late", 30, 30, 480),
    ("10:00", "13:00", "late", 60, 300, 180),
    ("08:00", "12:00", "present", 0, 360, 180),  # time before the shift does not count as present time
    ("09:00", "09:30", "present", 0, 510, 30),
    ("12:00", "18:00", "late", 180, 0, 360),
    ("17:00", "19:00", "late", 480, 0, 60),  # time after the shift does not count either
]


@pytest.mark.parametrize("index,case", list(enumerate(CASES)))
def test_late_early_and_present_minutes_match_a_hand_calculation(client, hr, index, case):
    time_in, time_out, state, late, early, present = case
    entry = manual(client, hr, hira(client, hr)["id"], f"2026-11-{index + 2:02d}", time_in, time_out)
    assert entry.status_code == 201, entry.text
    data = entry.json()
    assert (data["status"], data["late_minutes"], data["early_exit_minutes"], data["present_minutes"]) == (state, late, early, present)
    assert data["check_in_local"] == time_in and data["check_out_local"] == time_out


# ------------------------------------------------------------------ ATND-03: check-in and check-out


def test_check_in_and_out_are_labelled_manual(client, employee, clock):
    clock.set("2026-12-16 08:55")
    today = client.get(f"{API}/attendance/today", headers=employee).json()
    assert today["day_type"] == "working" and today["can_check_in"] and not today["can_check_out"]
    assert today["shift"]["name"] == "General" and today["timezone"] == "Asia/Karachi"

    done = client.post(CHECK_IN, json={"presence_confirmed": True}, headers=employee)
    assert done.status_code == 200, done.text
    record = done.json()
    assert record["check_in_source"] == "manual" and record["presence_confirmed"] is True
    assert record["status"] == "present" and record["late_minutes"] == 0 and record["check_in_local"] == "08:55"
    assert record["check_in_at"].endswith("Z")  # times are sent as UTC with a Z

    assert client.post(CHECK_IN, json={}, headers=employee).status_code == 409  # only once a day
    assert client.get(f"{API}/attendance/today", headers=employee).json()["can_check_out"] is True

    clock.set("2026-12-16 17:30")
    out = client.post(CHECK_OUT, headers=employee).json()
    assert out["check_out_source"] == "manual" and out["early_exit_minutes"] == 30 and out["present_minutes"] == 510  # 09:00 to 17:30; the minutes before the shift do not count
    assert client.post(CHECK_OUT, headers=employee).status_code == 409
    after = client.get(f"{API}/attendance/today", headers=employee).json()
    assert not after["can_check_in"] and not after["can_check_out"]


def test_late_check_in(client, employee, clock):
    clock.set("2026-12-16 09:25")
    record = client.post(CHECK_IN, json={}, headers=employee).json()
    assert record["status"] == "late" and record["late_minutes"] == 25


def test_check_out_needs_a_check_in(client, employee, clock):
    clock.set("2026-12-16 18:00")
    assert client.post(CHECK_OUT, headers=employee).status_code == 409


def test_day_types_in_today(client, employee, clock):
    clock.set("2026-12-20 10:00")  # Sunday: the branch's weekly off
    assert client.get(f"{API}/attendance/today", headers=employee).json()["day_type"] == "off"
    clock.set("2026-12-25 10:00")  # Quaid-e-Azam Day
    today = client.get(f"{API}/attendance/today", headers=employee).json()
    assert today["day_type"] == "holiday" and today["note"] == "Quaid-e-Azam Day"
    assert client.post(CHECK_IN, json={}, headers=employee).status_code == 200  # coming in on a holiday is allowed


def test_manager_and_hr_can_check_in_too(client, manager_lhr, hr, clock):
    clock.set("2026-12-16 09:00")
    assert client.post(CHECK_IN, json={}, headers=manager_lhr).status_code == 200
    assert client.post(CHECK_IN, json={}, headers=hr).status_code == 200


# ------------------------------------------------------------------ corrections (ATND-03)


def test_manager_corrects_an_entry_with_a_reason(client, employee, manager_lhr, clock):
    clock.set("2026-12-16 09:40")
    record = client.post(CHECK_IN, json={}, headers=employee).json()
    assert record["late_minutes"] == 40 and record["corrected"] is False

    body = {"check_in_at": "2026-12-16T09:05:00", "reason": "Gate camera shows arrival at 09:05"}
    fixed = client.patch(f"{API}/attendance/{record['id']}", json=body, headers=manager_lhr)
    assert fixed.status_code == 200, fixed.text
    data = fixed.json()
    assert data["check_in_local"] == "09:05" and data["status"] == "present" and data["late_minutes"] == 0
    assert data["corrected"] is True and data["correction_reason"].startswith("Gate camera")



def test_corrections_are_audited(client, employee, manager_lhr, admin, clock):
    clock.set("2026-12-16 09:40")
    record = client.post(CHECK_IN, json={}, headers=employee).json()
    client.patch(f"{API}/attendance/{record['id']}", json={"check_out_at": "2026-12-16T18:00:00", "reason": "Left at 18:00"}, headers=manager_lhr)
    logs = client.get(f"{API}/audit-logs?action=attendance_corrected", headers=admin).json()["items"]
    assert len(logs) == 1 and logs[0]["details"]["reason"] == "Left at 18:00"
    assert logs[0]["details"]["before"]["check_out"] is None and logs[0]["details"]["after"]["check_out"] == "18:00"


def test_correction_rules(client, employee, manager_lhr, manager_khi, clock):
    clock.set("2026-12-16 09:00")
    record = client.post(CHECK_IN, json={}, headers=employee).json()
    url = f"{API}/attendance/{record['id']}"
    assert client.patch(url, json={"check_in_at": "2026-12-16T08:00:00"}, headers=manager_lhr).status_code == 422  # reason is mandatory
    assert client.patch(url, json={"check_in_at": "2026-12-16T08:00:00", "reason": "x"}, headers=manager_lhr).status_code == 422
    assert client.patch(url, json={"reason": "No change given"}, headers=manager_lhr).status_code == 422
    assert client.patch(url, json={"check_in_at": "2026-12-15T08:00:00", "reason": "Wrong day"}, headers=manager_lhr).status_code == 422
    assert client.patch(url, json={"check_out_at": "2026-12-16T08:00:00", "reason": "Before check-in"}, headers=manager_lhr).status_code == 422
    assert client.patch(url, json={"check_in_at": "2026-12-16T08:00:00", "reason": "Employee cannot"}, headers=employee).status_code == 403
    assert client.patch(url, json={"check_in_at": "2026-12-16T08:00:00", "reason": "Other branch"}, headers=manager_khi).status_code == 404


def test_clearing_the_check_in_makes_the_day_absent(client, employee, hr, clock):
    clock.set("2026-12-16 09:00")
    record = client.post(CHECK_IN, json={}, headers=employee).json()
    cleared = client.patch(f"{API}/attendance/{record['id']}", json={"check_in_at": None, "reason": "Checked in by mistake"}, headers=hr)
    assert cleared.status_code == 200 and cleared.json()["status"] == "absent" and cleared.json()["check_in_at"] is None
    assert client.get(f"{API}/attendance/today", headers=employee).json()["can_check_in"] is True


def test_manual_entry_for_a_missing_day(client, hr, manager_khi, clock):
    clock.set("2026-12-16 12:00")
    person = hira(client, hr)
    assert manual(client, hr, person["id"], "2026-12-17", "09:00").status_code == 422  # future
    first = manual(client, hr, person["id"], "2026-12-15", "09:05", "18:00")
    assert first.status_code == 201 and first.json()["status"] == "present"
    assert manual(client, hr, person["id"], "2026-12-15", "09:00").status_code == 409  # correct it instead
    assert manual(client, manager_khi, person["id"], "2026-12-14", "09:00").status_code == 404  # another branch
    assert client.post(f"{API}/attendance", json={"employee_id": person["id"], "work_date": "2026-12-14", "reason": "No times"}, headers=hr).status_code == 422


# ------------------------------------------------------------------ lists and scope


def test_lists_follow_scope(client, employee, manager_lhr, manager_khi, hr, clock):
    clock.set("2026-12-16 09:00")
    client.post(CHECK_IN, json={}, headers=employee)
    client.post(CHECK_IN, json={}, headers=hr)
    assert client.get(f"{API}/attendance", headers=employee).json()["total"] == 1  # employees see only themselves
    assert client.get(f"{API}/attendance", headers=manager_lhr).json()["total"] == 2
    assert client.get(f"{API}/attendance", headers=manager_khi).json()["total"] == 0  # another branch
    assert client.get(f"{API}/attendance?status=late", headers=hr).json()["total"] == 0
    assert client.get(f"{API}/attendance?from=2026-12-17&to=2026-12-18", headers=hr).json()["total"] == 0
    assert client.get(f"{API}/attendance?status=sleeping", headers=hr).status_code == 422


# ------------------------------------------------------------------ ATND-07: daily summary and calendar


def test_daily_summary_counts_every_active_employee(client, employee, hr, manager_lhr, clock):
    clock.set("2026-12-16 10:00")
    client.post(CHECK_IN, json={}, headers=employee)
    summary = client.get(f"{API}/attendance/daily?date=2026-12-16", headers=hr).json()
    assert summary["totals"]["employees"] == 23  # 24 employees, one inactive
    assert summary["totals"]["late"] == 1 and summary["totals"]["not_marked"] == 22
    row = next(r for r in summary["rows"] if r["employee_code"] == find_employee(client, hr, "employee@dempo.test")["employee_code"])
    assert row["status"] == "late" and row["check_in_local"] == "10:00" and row["late_minutes"] == 60
    assert client.get(f"{API}/attendance/daily?date=2026-12-16", headers=manager_lhr).json()["totals"]["employees"] == 11
    assert client.get(f"{API}/attendance/daily", headers=employee).status_code == 403


def test_daily_summary_for_holiday_weekly_off_and_past_days(client, hr, clock):
    clock.set("2026-12-30 10:00")
    assert client.get(f"{API}/attendance/daily?date=2026-12-25", headers=hr).json()["totals"]["holiday"] == 23
    assert client.get(f"{API}/attendance/daily?date=2026-12-20", headers=hr).json()["totals"]["off"] == 23  # Sunday
    assert client.get(f"{API}/attendance/daily?date=2026-12-16", headers=hr).json()["totals"]["absent"] == 23  # nobody came
    assert client.get(f"{API}/attendance/daily?date=2027-01-05", headers=hr).json()["totals"]["upcoming"] == 23


def test_monthly_calendar_shows_each_status(client, employee, hr, manager_khi, clock):
    person = hira(client, hr)
    manual(client, hr, person["id"], "2026-12-01", "09:00", "18:00")
    manual(client, hr, person["id"], "2026-12-02", "09:30", "18:00")
    clock.set("2026-12-10 12:00")
    month = client.get(f"{API}/attendance/calendar?month=2026-12", headers=employee).json()
    by_day = {d["date"]: d for d in month["days"]}
    assert len(month["days"]) == 31 and month["employee_name"] == "Hira Javed"
    assert by_day["2026-12-01"]["status"] == "present" and by_day["2026-12-02"]["status"] == "late"
    assert by_day["2026-12-02"]["late_minutes"] == 30 and by_day["2026-12-02"]["check_in_local"] == "09:30"
    assert by_day["2026-12-03"]["status"] == "absent"  # a working day in the past with no entry
    assert by_day["2026-12-06"]["status"] == "off" and by_day["2026-12-06"]["weekday"] == "Sunday"
    assert by_day["2026-12-25"]["status"] == "holiday" and by_day["2026-12-25"]["note"] == "Quaid-e-Azam Day"
    assert by_day["2026-12-10"]["status"] == "not_marked" and by_day["2026-12-11"]["status"] == "upcoming"
    assert month["totals"]["present"] == 1 and month["totals"]["late"] == 1 and month["totals"]["holiday"] == 1

    assert client.get(f"{API}/attendance/calendar?month=2026-13", headers=employee).status_code == 422
    assert client.get(f"{API}/attendance/calendar?month=2026-12&employee_id={person['id']}", headers=hr).status_code == 200
    assert client.get(f"{API}/attendance/calendar?month=2026-12&employee_id={person['id']}", headers=manager_khi).status_code == 404


def test_employee_cannot_open_someone_elses_calendar(client, employee, hr):
    other = find_employee(client, hr, "ahmed.hassan@dempo.test")
    assert client.get(f"{API}/attendance/calendar?month=2026-12&employee_id={other['id']}", headers=employee).status_code == 404


# ------------------------------------------------------------------ ATND-10: end of day


def test_close_day_marks_absent_and_closes_open_entries(client, employee, admin, clock, db_session):
    clock.set("2026-12-16 09:00")
    client.post(CHECK_IN, json={}, headers=employee)  # checks in, never checks out
    clock.set("2026-12-17 00:10")
    closed = client.post(f"{API}/attendance/close-day", headers=admin)  # default: yesterday
    assert closed.status_code == 200, closed.text
    assert closed.json() == {"date": "2026-12-16", "absent_marked": 22, "auto_checkouts": 1}

    record = client.get(f"{API}/attendance?from=2026-12-16&to=2026-12-16&employee_id={hira(client, admin)['id']}", headers=admin).json()["items"][0]
    assert record["check_out_source"] == "auto" and record["check_out_local"] == "18:00" and record["early_exit_minutes"] == 0
    assert client.get(f"{API}/attendance?status=absent&from=2026-12-16&to=2026-12-16", headers=admin).json()["total"] == 22

    again = client.post(f"{API}/attendance/close-day", headers=admin).json()  # safe to run twice
    assert again["absent_marked"] == 0 and again["auto_checkouts"] == 0
    with db_session() as db:
        assert len(list(db.scalars(select(Attendance).where(Attendance.work_date.isnot(None))))) == 23


def test_close_day_skips_weekly_off_and_holidays(client, admin, clock):
    clock.set("2026-12-30 10:00")
    assert client.post(f"{API}/attendance/close-day?date=2026-12-20", headers=admin).json()["absent_marked"] == 0  # Sunday
    assert client.post(f"{API}/attendance/close-day?date=2026-12-25", headers=admin).json()["absent_marked"] == 0  # holiday
    assert client.post(f"{API}/attendance/close-day?date=2026-12-30", headers=admin).status_code == 422  # today is not over
    assert client.post(f"{API}/attendance/close-day?date=2026-12-31", headers=admin).status_code == 422


def test_close_day_permissions(client, employee, manager_lhr, hr):
    assert client.post(f"{API}/attendance/close-day", headers=employee).status_code == 403
    assert client.post(f"{API}/attendance/close-day", headers=manager_lhr).status_code == 403
    assert client.post(f"{API}/attendance/close-day?date=2026-12-09", headers=hr).status_code == 200  # HR may run it


def test_scheduler_endpoint_needs_the_secret(client, monkeypatch):
    path = f"{API}/attendance/cron/close-day"
    assert client.get(path).status_code == 503  # no secret configured
    monkeypatch.setattr(settings, "cron_secret", "s3cret-value")
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
    good = client.get(path, headers={"Authorization": "Bearer s3cret-value"})
    assert good.status_code == 200 and "absent_marked" in good.json()


# ------------------------------------------------------------------ marking from the Team table


def test_manager_marks_check_in_and_out_from_the_team_table(client, employee, manager_lhr, hr, clock):
    clock.set("2026-12-16 09:30")
    emp = hira(client, hr)
    MARK = f"{API}/attendance/mark"
    assert client.post(MARK, json={"employee_id": emp["id"], "action": "check_out"}, headers=manager_lhr).status_code == 409  # not in yet
    done = client.post(MARK, json={"employee_id": emp["id"], "action": "check_in"}, headers=manager_lhr)
    assert done.status_code == 200, done.text
    assert done.json()["check_in_source"] == "manual" and done.json()["status"] == "late"
    assert client.post(MARK, json={"employee_id": emp["id"], "action": "check_in"}, headers=manager_lhr).status_code == 409
    clock.set("2026-12-16 18:10")
    out = client.post(MARK, json={"employee_id": emp["id"], "action": "check_out", "reason": "Left from the desk"}, headers=manager_lhr)
    assert out.status_code == 200 and out.json()["check_out_at"]
    assert client.post(MARK, json={"employee_id": emp["id"], "action": "check_out"}, headers=manager_lhr).status_code == 409
    row = next(r for r in client.get(f"{API}/attendance/daily?date=2026-12-16", headers=manager_lhr).json()["rows"] if r["employee_id"] == emp["id"])
    assert row["check_in_local"] == "09:30" and row["check_out_local"] == "18:10"
    assert client.post(MARK, json={"employee_id": emp["id"], "action": "check_in"}, headers=employee).status_code == 403
