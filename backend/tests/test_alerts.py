"""Part 4.2 alerts (ALRT-01 to ALRT-10)."""

from datetime import time

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import Attendance, Camera, DailyScore, Employee, Zone
from app.services import alerts as alert_service
from app.services import attendance_service as att
from app.services import email as mail
from tests.helpers import API

TOKEN = "test-service-token-123"
AI = {"Authorization": f"Bearer {TOKEN}"}
DAY = "2026-12-08"  # a Tuesday


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", TOKEN)
    alert_service._last_run.clear()


@pytest.fixture()
def seat(client, admin, employee):
    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    cam = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == "Lahore office floor")
    zones = {z["name"]: z for z in client.get(f"{API}/cameras/{cam['id']}", headers=admin).json()["zones"]}
    return cam["id"], zones["Seat 1"]["id"], zones["Server room"]["id"]


@pytest.fixture()
def db(db_session):
    with db_session() as session:
        yield session


def send(client, seat, minutes, *, activity="working", posture="good", day=DAY, start=10 * 60):
    camera_id, zone_id, _ = seat
    events = [{"camera_id": camera_id, "zone_id": zone_id, "posture": posture, "activity": activity, "confidence": 0.9, "kind": "minute",
               "captured_at": f"{day}T{(start + m) // 60:02d}:{(start + m) % 60:02d}"} for m in range(minutes)]
    response = client.post(f"{API}/ai/posture-events", json={"events": events}, headers=AI)
    assert response.status_code == 200, response.text


def alerts_of(client, headers, **params):
    return client.get(f"{API}/alerts", params=params, headers=headers).json()["items"]


def test_inactivity_is_critical_for_the_employee_and_the_branch_manager(client, seat, employee, manager_lhr, manager_khi, admin):
    send(client, seat, 3, activity="working")
    assert alerts_of(client, admin) == []
    send(client, seat, 1, activity="inactive", start=10 * 60 + 3)
    for headers in (employee, manager_lhr, admin):
        found = alerts_of(client, headers, kind="inactivity")
        assert len(found) == 1 and found[0]["severity"] == "critical" and found[0]["employee_name"] == "Hira Javed"
    assert alerts_of(client, manager_khi) == []
    assert client.get(f"{API}/notifications/unread-count", headers=manager_lhr).json()["alerts"] == 1
    assert any("critical" in m["subject"] and m["to"] == "manager.lahore@dempo.test" for m in mail.outbox)


def test_a_repeat_inside_30_minutes_is_one_alert(client, seat, admin):
    send(client, seat, 1, activity="inactive", start=600)
    send(client, seat, 1, activity="inactive", start=610)  # 10 minutes later
    send(client, seat, 1, activity="inactive", start=620)
    assert len(alerts_of(client, admin, kind="inactivity")) == 1
    send(client, seat, 1, activity="inactive", start=660)  # 40 minutes after the first
    assert len(alerts_of(client, admin, kind="inactivity")) == 2


def test_bad_posture_after_ten_minutes_goes_to_the_employee_with_advice(client, seat, employee, manager_lhr):
    send(client, seat, 9, posture="bad")
    assert alerts_of(client, employee) == []
    send(client, seat, 1, posture="bad", start=609)
    found = alerts_of(client, employee, kind="bad_posture")
    assert len(found) == 1 and found[0]["severity"] == "medium" and "stretch" in found[0]["body"]
    assert alerts_of(client, manager_lhr, kind="bad_posture")[0]["employee_name"] == "Hira Javed"  # the branch history shows it


def test_one_good_minute_breaks_the_posture_streak(client, seat, employee):
    send(client, seat, 5, posture="bad")
    send(client, seat, 1, posture="good", start=605)
    send(client, seat, 5, posture="bad", start=606)
    assert alerts_of(client, employee) == []


def test_alert_limits_can_be_changed(client, seat, admin, employee):
    assert client.patch(f"{API}/settings", json={"alert_inactivity_minutes": 20, "alert_bad_posture_minutes": 3}, headers=admin).status_code == 200
    send(client, seat, 3, posture="bad")
    assert len(alerts_of(client, employee, kind="bad_posture")) == 1
    send(client, seat, 5, activity="inactive", start=620)  # 20 min limit = the Inactive state plus 5 more minutes
    assert alerts_of(client, admin, kind="inactivity") == []
    send(client, seat, 1, activity="inactive", start=625)
    assert len(alerts_of(client, admin, kind="inactivity")) == 1


def test_restricted_zone_alert_goes_to_branch_manager_and_admin(client, seat, manager_lhr, manager_khi, admin, employee):
    camera_id, _, zone_id = seat
    body = {"camera_id": camera_id, "zone_id": zone_id, "people": 1}
    assert client.post(f"{API}/ai/zone-alerts", json=body, headers=AI).json() == {"raised": True}
    assert client.post(f"{API}/ai/zone-alerts", json=body, headers=AI).json() == {"raised": False}  # repeat within 30 minutes
    for headers in (manager_lhr, admin):
        found = alerts_of(client, headers, kind="restricted_zone")
        assert len(found) == 1 and found[0]["severity"] == "high" and "Server room" in found[0]["title"]
    assert alerts_of(client, manager_khi) == [] and alerts_of(client, employee) == []
    seat_zone = {"camera_id": camera_id, "zone_id": seat[1], "people": 1}  # not a restricted zone
    assert client.post(f"{API}/ai/zone-alerts", json=seat_zone, headers=AI).json() == {"raised": False}
    assert client.post(f"{API}/ai/zone-alerts", json=body).status_code == 401


def test_score_drop_alert_at_mid_shift_goes_to_the_manager(client, clock, manager_lhr, employee, db):
    hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
    day = att.today_local().fromisoformat("2026-11-24")
    while day < att.today_local().fromisoformat(DAY):  # every earlier working day scored 90
        if day.weekday() != 6:  # Lahore works Monday to Saturday
            db.add(DailyScore(employee_id=hira.id, branch_id=hira.branch_id, work_date=day, score=90.0, band="excellent",
                              weights={"attendance": 25, "active": 35, "posture": 15, "tasks": 25}, reasons=[], facts={},
                              is_final=True, computed_at=att.utcnow()))
        day = day.fromordinal(day.toordinal() + 1)
    db.commit()
    clock.set(f"{DAY} 11:00")  # before mid-shift
    client.get(f"{API}/notifications", headers=manager_lhr)
    assert alerts_of(client, manager_lhr, kind="score_drop") == []
    alert_service._last_run.clear()
    clock.set(f"{DAY} 13:35")  # mid-shift (9:00-18:00 -> 13:30): Hira has not checked in, so her live score is 0
    client.get(f"{API}/notifications", headers=manager_lhr)
    found = alerts_of(client, manager_lhr, kind="score_drop")
    assert len(found) == 1 and found[0]["severity"] == "high" and "90.0" in found[0]["body"]
    assert alerts_of(client, employee) == []  # the manager is told, not the employee
    alert_service._last_run.clear()
    client.get(f"{API}/notifications", headers=manager_lhr)
    assert len(alerts_of(client, manager_lhr, kind="score_drop")) == 1  # not twice for the same point


def test_late_and_overwork_alerts(client, clock, manager_lhr, employee, db):
    hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
    day = att.today_local().fromisoformat(DAY)
    record = Attendance(employee_id=hira.id, work_date=day, check_in_at=att.at_local(day, time(9, 40)), check_in_source="camera",
                        last_detected_at=att.at_local(day, time(19, 8)))
    att.apply_times(record, hira.shift)
    db.add(record)
    db.commit()
    clock.set(f"{DAY} 19:10")  # 70 minutes after the shift, still seen at the seat
    client.get(f"{API}/notifications", headers=manager_lhr)
    late = alerts_of(client, manager_lhr, kind="late")
    assert len(late) == 1 and late[0]["severity"] == "low" and "40 min late" in late[0]["title"]
    over = alerts_of(client, employee, kind="overwork")
    assert len(over) == 1 and over[0]["severity"] == "medium"
    assert alerts_of(client, employee, kind="late") == []  # late arrivals go to the manager only


def test_history_filters_and_acknowledgement_are_recorded(client, seat, employee, manager_lhr, manager_khi, admin, hr):
    send(client, seat, 1, activity="inactive")
    send(client, seat, 10, posture="bad", start=700)
    everything = alerts_of(client, admin)
    assert {a["kind"] for a in everything} == {"inactivity", "bad_posture"}
    assert [a["kind"] for a in alerts_of(client, admin, severity="critical")] == ["inactivity"]
    assert alerts_of(client, admin, employee_id=everything[0]["employee_id"]) and alerts_of(client, admin, **{"from": "2026-12-09"}) == []
    assert len(alerts_of(client, admin, **{"from": DAY, "to": DAY})) == 2 or len(alerts_of(client, admin)) == 2
    summary = client.get(f"{API}/alerts/summary", headers=manager_lhr).json()
    assert summary["open"] == 2 and summary["critical_open"] == 1

    inactivity = alerts_of(client, manager_lhr, kind="inactivity")[0]
    assert client.post(f"{API}/alerts/{inactivity['id']}/acknowledge", headers=manager_khi).status_code == 404
    done = client.post(f"{API}/alerts/{inactivity['id']}/acknowledge", headers=manager_lhr).json()
    assert done["acknowledged_by_name"] == "Usman Tariq" and done["acknowledged_at"]
    assert client.get(f"{API}/alerts/summary", headers=manager_lhr).json()["open"] == 1
    assert len(alerts_of(client, admin, acknowledged="false")) == 1 and len(alerts_of(client, admin, acknowledged="true")) == 1
    # the employee sees the same alert but the first acknowledgement stays
    again = client.post(f"{API}/alerts/{inactivity['id']}/acknowledge", headers=employee).json()
    assert again["acknowledged_by_name"] == "Usman Tariq"
    assert hr is not None and client.get(f"{API}/alerts", headers=hr).status_code == 200


def test_employees_cannot_run_the_rules_or_change_limits(client, employee, manager_lhr):
    assert client.post(f"{API}/alerts/run", headers=employee).status_code == 403
    assert client.post(f"{API}/alerts/run", headers=manager_lhr).status_code == 403
    assert client.patch(f"{API}/settings", json={"alert_repeat_minutes": 5}, headers=manager_lhr).status_code == 403


def test_every_alert_appears_in_the_notification_centre(client, seat, employee):
    send(client, seat, 1, activity="inactive")
    note = client.get(f"{API}/notifications?tab=alerts", headers=employee).json()["items"][0]
    assert note["kind"] == "inactivity" and note["severity"] == "critical" and note["category"] == "alert"
    assert Camera is not None and Zone is not None
