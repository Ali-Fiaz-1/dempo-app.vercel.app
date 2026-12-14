"""ALRT-09: notification centre tabs, unread counter, mark as read, and the attendance reminder."""

from tests.conftest import auth_headers
from tests.helpers import API

NOTES = f"{API}/notifications"


def items(client, headers, tab="all"):
    return client.get(f"{NOTES}?tab={tab}", headers=headers).json()["items"]


def checkin_reminders(client, headers):
    return [n for n in items(client, headers, "reminders") if n["kind"] == "checkin_reminder"]


def test_checkin_reminder_after_shift_start_plus_grace(client, employee, clock):
    clock.set("2026-12-16 09:05")  # Wednesday, shift 09:00 with 10 minutes grace
    assert checkin_reminders(client, employee) == []
    clock.set("2026-12-16 09:11")
    reminders = checkin_reminders(client, employee)
    assert len(reminders) == 1 and reminders[0]["title"] == "You have not checked in yet" and reminders[0]["link"] == "/attendance"
    assert len(checkin_reminders(client, employee)) == 1  # created once per day

    clock.set("2026-12-17 08:55")
    assert client.post(f"{API}/attendance/check-in", json={"presence_confirmed": True}, headers=employee).status_code == 200
    clock.set("2026-12-17 09:30")
    assert len(checkin_reminders(client, employee)) == 1  # checked in: no reminder for the 17th


def test_no_checkin_reminder_on_holiday_off_day_or_after_shift(client, employee, clock):
    for moment in ("2026-12-25 10:00", "2026-12-20 10:00", "2026-12-16 18:30"):  # holiday, Sunday, after shift end
        clock.set(moment)
        assert checkin_reminders(client, employee) == [], moment


def test_no_checkin_reminder_on_approved_leave(client, employee, manager_lhr, clock):
    clock.set("2026-12-15 12:00")
    leave = client.post(f"{API}/leave/requests", json={"leave_type": "casual", "start_date": "2026-12-16", "end_date": "2026-12-16"}, headers=employee).json()
    client.post(f"{API}/leave/requests/{leave['id']}/approve", json={}, headers=manager_lhr)
    assert any(n["kind"] == "leave_approved" for n in items(client, employee))
    before = len(checkin_reminders(client, employee))  # the 15th's own reminder (not checked in by noon)
    clock.set("2026-12-16 10:00")
    assert len(checkin_reminders(client, employee)) == before


def test_tabs_counter_and_mark_read(client, employee, hr, clock):
    clock.set("2026-12-16 09:30")
    client.post(f"{API}/announcements", json={"title": "Office closed Friday", "body": "Maintenance"}, headers=hr)
    count = client.get(f"{NOTES}/unread-count", headers=employee).json()
    assert count == {"total": 2, "alerts": 0, "reminders": 1, "info": 1}
    assert {n["kind"] for n in items(client, employee)} == {"checkin_reminder", "announcement"}
    assert [n["kind"] for n in items(client, employee, "reminders")] == ["checkin_reminder"]
    assert items(client, employee, "alerts") == []

    first = items(client, employee, "unread")[0]
    read = client.post(f"{NOTES}/{first['id']}/read", headers=employee)
    assert read.status_code == 200 and read.json()["read_at"].endswith("Z")
    assert client.get(f"{NOTES}/unread-count", headers=employee).json()["total"] == 1
    assert len(items(client, employee, "unread")) == 1
    assert client.post(f"{NOTES}/{first['id']}/read", headers=hr).status_code == 404  # someone else's
    assert client.post(f"{NOTES}/read-all", headers=employee).json() == {"marked": 1}
    assert client.get(f"{NOTES}/unread-count", headers=employee).json()["total"] == 0
    assert client.get(NOTES, params={"tab": "later"}, headers=employee).status_code == 422


def test_run_reminders_for_everyone(client, admin, employee, clock):
    clock.set("2026-12-16 09:30")
    assert client.post(f"{NOTES}/run-reminders", headers=employee).status_code == 403
    first = client.post(f"{NOTES}/run-reminders", headers=admin).json()
    assert first["created"] == 6  # the six demo accounts, none checked in
    assert client.post(f"{NOTES}/run-reminders", headers=admin).json()["created"] == 0
    karachi = auth_headers(client, "manager.karachi@dempo.test")
    assert len(checkin_reminders(client, karachi)) == 1
