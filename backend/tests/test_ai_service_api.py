"""Part 3.3: the camera list for the AI service and browser webcam mode."""

import pytest

from app.core.config import settings
from tests.helpers import API

TOKEN = "test-service-token-123"
AI = {"Authorization": f"Bearer {TOKEN}"}
WEBCAM = f"{API}/monitoring/webcam-events"


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", TOKEN)


def test_ai_gets_the_cameras_to_run_with_zones(client, admin):
    assert client.get(f"{API}/ai/cameras").status_code == 401
    assert client.get(f"{API}/ai/cameras", headers=admin).status_code == 401  # a user token is not the service token
    cameras = client.get(f"{API}/ai/cameras", headers=AI).json()
    assert len(cameras) == 3
    lahore = next(c for c in cameras if c["name"] == "Lahore office floor")
    assert lahore["source_type"] == "simulated" and lahore["simulated_source"] and lahore["frame_interval_seconds"] >= 1
    assert lahore["zones"] and {"id", "name", "zone_type", "polygon", "has_employee"} <= set(lahore["zones"][0])


def test_inactive_cameras_are_not_sent(client, admin):
    cam = client.get(f"{API}/ai/cameras", headers=AI).json()[0]
    assert client.patch(f"{API}/cameras/{cam['id']}", json={"is_active": False}, headers=admin).status_code == 200
    assert cam["id"] not in [c["id"] for c in client.get(f"{API}/ai/cameras", headers=AI).json()]


def minute(**kw):
    return {"kind": "minute", "posture": "good", "activity": "working", "confidence": 0.9, **kw}


def test_webcam_results_are_stored_for_the_signed_in_employee(client, employee, hr):
    # the monitoring notice is accepted at first sign-in by the demo employee in tests
    assert client.post(f"{API}/auth/accept-monitoring-notice", headers=employee).status_code == 200
    ok = client.post(WEBCAM, json={"events": [minute(), minute(posture="bad", reasons=["head pushed forward"])]}, headers=employee)
    assert ok.status_code == 200 and ok.json()["stored"] == 2
    mine = client.get(f"{API}/posture-events", headers=employee).json()
    assert mine["total"] == 2 and {e["posture"] for e in mine["items"]} == {"good", "bad"}
    assert all(e["zone_id"] is None and e["employee_id"] for e in mine["items"])


def test_webcam_needs_the_notice_and_a_signed_in_user(client, employee):
    assert client.post(WEBCAM, json={"events": [minute()]}).status_code == 401
    refused = client.post(WEBCAM, json={"events": [minute()]}, headers=employee)
    assert refused.status_code == 403 and "notice" in refused.text.lower()


def test_webcam_camera_is_system_made_and_never_alerts(client, admin, employee):
    client.post(f"{API}/auth/accept-monitoring-notice", headers=employee)
    client.post(WEBCAM, json={"events": [minute()]}, headers=employee)
    cams = client.get(f"{API}/cameras", headers=admin).json()
    web = [c for c in cams if c["source_type"] == "webcam"]
    assert len(web) == 1 and web[0]["status"] == "online"
    assert all(c["source_type"] != "webcam" for c in client.get(f"{API}/ai/cameras", headers=AI).json())
    made = client.post(f"{API}/cameras", json={"branch_id": web[0]["branch_id"], "name": "x web", "source_type": "webcam"}, headers=admin)
    assert made.status_code == 422
