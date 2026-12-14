"""ATND-02 automatic attendance from the seat zone and ATND-05 breaks, fed by the AI's posture results.

The ingest endpoint caps times at the real "now", so these tests use days that are already over (early Dec 2026).
"""

import pytest

from app.core.config import settings
from tests.helpers import API

TOKEN = "test-service-token-123"
AI = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", TOKEN)


@pytest.fixture()
def seat(client, admin, employee):
    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    cam = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == "Lahore office floor")
    zones = {z["name"]: z for z in client.get(f"{API}/cameras/{cam['id']}", headers=admin).json()["zones"]}
    return cam["id"], zones["Seat 1"]["id"]  # Hira Javed's seat


def send(client, seat, day, *moments, activity="working"):
    camera_id, zone_id = seat
    events = [{"camera_id": camera_id, "zone_id": zone_id, "posture": "good", "activity": activity, "confidence": 0.9,
               "kind": "minute", "captured_at": f"{day}T{m}"} for m in moments]
    response = client.post(f"{API}/ai/posture-events", json={"events": events}, headers=AI)
    assert response.status_code == 200, response.text
    return response.json()


def record(client, headers, day):
    items = client.get(f"{API}/attendance?from={day}&to={day}&search=Hira", headers=headers).json()["items"]
    return next((r for r in items if r["employee_name"] == "Hira Javed"), None)


DAY = "2026-12-07"  # a Monday


def test_check_in_breaks_check_out_and_return(client, seat, manager_lhr):
    send(client, seat, DAY, "08:50")  # before the shift window: ignored
    assert record(client, manager_lhr, DAY) is None
    send(client, seat, DAY, "09:04", "09:05")
    first = record(client, manager_lhr, DAY)
    assert first["check_in_local"] == "09:04" and first["check_in_source"] == "camera" and first["presence_confirmed"]
    assert first["status"] == "present" and first["late_minutes"] == 0

    send(client, seat, DAY, "09:20", "09:23")  # away 09:05-09:20 (15 min, a break); 3 minutes is not a break
    assert (record(client, manager_lhr, DAY)["break_minutes"], record(client, manager_lhr, DAY)["break_count"]) == (15, 1)

    send(client, seat, DAY, "09:40", activity="absent")  # absent 17 minutes: still checked in
    assert record(client, manager_lhr, DAY)["check_out_local"] is None
    send(client, seat, DAY, "09:54", activity="absent")  # absent 31 minutes: checked out at the last detection
    out = record(client, manager_lhr, DAY)
    assert out["check_out_local"] == "09:23" and out["check_out_source"] == "camera"

    send(client, seat, DAY, "10:10")  # back: the camera check-out is undone and the absence is a break
    back = record(client, manager_lhr, DAY)
    assert back["check_out_local"] is None and back["break_minutes"] == 15 + 47 and back["break_count"] == 2
    assert back["break_over_minutes"] == 2  # allowance 60 minutes


def test_late_camera_check_in_and_close_day(client, seat, manager_lhr, hr):
    send(client, seat, DAY, "09:25", "12:00", "17:50")
    late = record(client, manager_lhr, DAY)
    assert late["status"] == "late" and late["late_minutes"] == 25
    assert late["break_minutes"] == 155 + 350  # every absence of 5+ minutes between results counts
    closed = client.post(f"{API}/attendance/close-day?date={DAY}", headers=hr).json()
    assert closed["auto_checkouts"] == 1
    done = record(client, manager_lhr, DAY)
    assert done["check_out_local"] == "17:50" and done["check_out_source"] == "camera" and done["early_exit_minutes"] == 10


def test_still_at_seat_after_shift_end_checks_out_at_shift_end(client, seat, manager_lhr, hr):
    day = "2026-12-08"
    send(client, seat, day, "09:00", "17:59", "18:20")  # 18:20 is outside the shift window
    client.post(f"{API}/attendance/close-day?date={day}", headers=hr)
    assert record(client, manager_lhr, day)["check_out_local"] == "17:59"
    day = "2026-12-09"
    send(client, seat, day, "09:00", "18:00")
    client.post(f"{API}/attendance/close-day?date={day}", headers=hr)
    assert record(client, manager_lhr, day)["check_out_local"] == "18:00"


def test_manual_check_in_is_kept(client, seat, employee, manager_lhr, clock):
    day = "2026-12-10"
    clock.set(f"{day} 08:58")
    client.post(f"{API}/attendance/check-in", json={"presence_confirmed": True}, headers=employee)
    send(client, seat, day, "09:30", "09:45")
    kept = record(client, manager_lhr, day)
    assert kept["check_in_local"] == "08:58" and kept["check_in_source"] == "manual" and kept["break_minutes"] == 15


def test_no_automatic_attendance_on_off_day_or_without_consent(client, seat, manager_lhr, admin):
    send(client, seat, "2026-12-06", "10:00")  # Sunday
    assert record(client, manager_lhr, "2026-12-06") is None
    # Ahmed Hassan (seat 2) has no account, so he never accepted the notice: nothing is stored
    cam = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == "Lahore office floor")
    zone = next(z for z in client.get(f"{API}/cameras/{cam['id']}", headers=admin).json()["zones"] if z["name"] == "Seat 2")
    result = client.post(f"{API}/ai/posture-events", json={"events": [{"camera_id": cam["id"], "zone_id": zone["id"], "posture": "good",
                         "activity": "working", "confidence": 0.9, "captured_at": f"{DAY}T10:00"}]}, headers=AI).json()
    assert result["skipped_no_consent"] == 1
    items = client.get(f"{API}/attendance?from={DAY}&to={DAY}", headers=manager_lhr).json()["items"]
    assert not [r for r in items if r["employee_name"] == "Ahmed Hassan"]
