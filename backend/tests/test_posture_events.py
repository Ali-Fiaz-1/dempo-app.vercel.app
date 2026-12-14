"""POST-06: events from the AI service; AUTH-11: nothing is recorded before the monitoring notice is accepted."""

import pytest

from app.core.config import settings
from tests.helpers import API

INGEST = f"{API}/ai/posture-events"
TOKEN = "test-service-token-123"
AI = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", TOKEN)


def lahore(client, admin):
    camera = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == "Lahore office floor")
    zones = {z["name"]: z for z in client.get(f"{API}/cameras/{camera['id']}", headers=admin).json()["zones"]}
    return camera, zones


def event(camera, zone=None, **overrides):
    body = {"camera_id": camera["id"], "posture": "good", "activity": "working", "confidence": 0.91, "kind": "minute"}
    if zone:
        body["zone_id"] = zone["id"]
    return {**body, **overrides}


def send(client, *events, headers=AI):
    return client.post(INGEST, json={"events": list(events)}, headers=headers)


def stored(client, headers, **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client.get(f"{API}/posture-events?{query}", headers=headers).json()


# ------------------------------------------------------------------ the service token


def test_endpoint_is_off_without_a_token_and_rejects_a_wrong_one(client, admin, monkeypatch):
    camera, _ = lahore(client, admin)
    assert send(client, event(camera), headers={}).status_code == 401
    assert send(client, event(camera), headers={"Authorization": "Bearer nope"}).status_code == 401
    assert send(client, event(camera), headers=admin).status_code == 401  # a user login is not a service token
    monkeypatch.setattr(settings, "ai_service_token", None)
    assert send(client, event(camera)).status_code == 503


# ------------------------------------------------------------------ AUTH-11: consent


def test_nothing_is_stored_for_an_employee_until_the_notice_is_accepted(client, admin, employee):
    camera, zones = lahore(client, admin)
    seat = zones["Seat 1"]  # Hira's seat
    before = send(client, event(camera, seat)).json()
    assert before["stored"] == 0 and before["skipped_no_consent"] == 1
    assert stored(client, admin, camera_id=camera["id"])["total"] == 0

    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    after = send(client, event(camera, seat)).json()
    assert after["stored"] == 1 and after["skipped_no_consent"] == 0
    assert stored(client, admin, camera_id=camera["id"])["total"] == 1


def test_a_seat_without_an_account_records_nothing(client, admin):
    camera, zones = lahore(client, admin)
    seat_2 = zones["Seat 2"]  # Ahmed Hassan has no login account in the demo data
    result = send(client, event(camera, seat_2)).json()
    assert result["stored"] == 0 and result["skipped_no_consent"] == 1


def test_events_without_a_person_are_stored(client, admin):
    camera, zones = lahore(client, admin)
    result = send(client, event(camera, zones["Main door"], posture="uncertain", activity=None), event(camera)).json()
    assert result["stored"] == 2 and result["skipped_no_consent"] == 0


# ------------------------------------------------------------------ what is stored


def test_stored_event_has_employee_zone_posture_activity_confidence_and_time(client, admin, employee):
    camera, zones = lahore(client, admin)
    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    body = event(
        camera, zones["Seat 1"], kind="change", posture="bad", activity="idle", confidence=0.73, torso_lean_deg=24.5,
        neck_forward_ratio=0.5, reasons=["torso leaning 24°"], captured_at="2026-12-10T09:30:00+05:00",
    )
    assert send(client, body).json()["stored"] == 1
    saved = stored(client, admin, employee_id=zones["Seat 1"]["employee"]["id"])["items"][0]
    assert saved["employee_id"] == zones["Seat 1"]["employee"]["id"] and saved["zone_id"] == zones["Seat 1"]["id"]
    assert (saved["posture"], saved["activity"], saved["kind"], saved["confidence"]) == ("bad", "idle", "change", 0.73)
    assert saved["reasons"] == ["torso leaning 24°"] and saved["torso_lean_deg"] == 24.5
    assert saved["captured_at"] == "2026-12-10T04:30:00Z"  # 09:30 Pakistan time is 04:30 UTC


def test_time_defaults_to_now_and_the_future_is_clamped(client, admin):
    camera, _ = lahore(client, admin)
    send(client, event(camera), event(camera, captured_at="2099-01-01T00:00:00Z"))
    items = stored(client, admin, camera_id=camera["id"])["items"]
    assert len(items) == 2 and all(i["captured_at"] < "2099" for i in items)


def test_camera_is_marked_online_when_it_sends_events(client, admin):
    camera, _ = lahore(client, admin)
    client.patch(f"{API}/cameras/{camera['id']}", json={"is_active": True}, headers=admin)
    result = send(client, event(camera)).json()
    assert result["camera_status"] == "online"
    detail = client.get(f"{API}/cameras/{camera['id']}", headers=admin).json()
    assert detail["status"] == "online" and detail["last_seen_at"]


# ------------------------------------------------------------------ bad input


def test_unknown_camera_or_wrong_zone_is_skipped(client, admin):
    camera, zones = lahore(client, admin)
    khi = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == "Karachi office floor")
    nowhere = "00000000-0000-0000-0000-000000000000"
    result = send(client, event({"id": nowhere}), event(khi, zones["Seat 1"]), event(camera, {"id": nowhere})).json()
    assert (result["stored"], result["skipped_unknown"]) == (0, 3)


def test_event_validation(client, admin):
    camera, _ = lahore(client, admin)
    assert send(client, event(camera, confidence=1.5)).status_code == 422
    assert send(client, event(camera, posture="slouching")).status_code == 422
    assert send(client, event(camera, activity="dancing")).status_code == 422
    assert client.post(INGEST, json={"events": []}, headers=AI).status_code == 422
    assert client.post(INGEST, json={"events": [event(camera)] * 501}, headers=AI).status_code == 422
    assert client.post(INGEST, json={"camera_id": camera["id"]}, headers=AI).status_code == 422


# ------------------------------------------------------------------ viewing (privacy)


def test_who_can_read_events(client, admin, employee, manager_lhr, manager_khi, hr):
    camera, zones = lahore(client, admin)
    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    send(client, event(camera, zones["Seat 1"]), event(camera))
    assert stored(client, admin)["total"] == 2
    assert stored(client, manager_lhr)["total"] == 2  # their branch's camera
    assert stored(client, manager_khi)["total"] == 0  # another branch
    assert stored(client, employee)["total"] == 1  # only their own result
    assert client.get(f"{API}/posture-events", headers=hr).status_code == 403
    assert len(stored(client, admin, kind="minute", page_size=1)["items"]) == 1
