"""CAMR-03 camera health, CAMR-07 live view with a view log, ATND-06 entry/exit headcount."""

import pytest

from app.core.config import settings
from tests.helpers import API

TOKEN = "test-service-token-123"
AI = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", TOKEN)


def camera(client, admin, name="Lahore office floor"):
    cam = next(c for c in client.get(f"{API}/cameras", headers=admin).json() if c["name"] == name)
    zones = {z["name"]: z for z in client.get(f"{API}/cameras/{cam['id']}", headers=admin).json()["zones"]}
    return cam, zones


def beat(client, cam_id, frames=60, period=60):
    return client.post(f"{API}/ai/camera-heartbeat", json={"heartbeats": [{"camera_id": cam_id, "frames_analysed": frames, "period_seconds": period}]}, headers=AI)


def health(client, headers, name="Lahore office floor"):
    return next(c for c in client.get(f"{API}/camera-health", headers=headers).json() if c["name"] == name)


def alerts(client, headers):
    return [n for n in client.get(f"{API}/notifications?tab=alerts", headers=headers).json()["items"] if n["kind"] == "camera_offline"]


# ------------------------------------------------------------------ CAMR-03


def test_heartbeat_needs_the_service_token(client, admin):
    cam, _ = camera(client, admin)
    assert client.post(f"{API}/ai/camera-heartbeat", json={"heartbeats": [{"camera_id": cam["id"], "frames_analysed": 1, "period_seconds": 60}]}).status_code == 401


def test_seeded_cameras_without_frames_are_offline_without_alert(client, admin, manager_lhr, clock):
    clock.set("2026-12-16 10:00")
    assert {c["status"] for c in client.get(f"{API}/camera-health", headers=admin).json()} == {"offline"}
    assert alerts(client, manager_lhr) == []  # never worked, so nothing went offline


def test_online_then_offline_after_two_minutes_with_alert(client, admin, manager_lhr, manager_khi, hr, clock):
    clock.set("2026-12-16 10:00")
    cam, _ = camera(client, admin)
    result = beat(client, cam["id"]).json()
    assert result["cameras"][0]["status"] == "online" and result["cameras"][0]["last_fps"] == 1.0 and result["unknown"] == 0
    clock.set("2026-12-16 10:01:50")
    assert health(client, manager_lhr)["status"] == "online"
    clock.set("2026-12-16 10:02:01")  # no frames for 2 minutes
    assert health(client, manager_lhr)["status"] == "offline"
    for headers in (admin, manager_lhr):
        found = alerts(client, headers)
        assert len(found) == 1 and found[0]["severity"] == "medium" and found[0]["category"] == "alert"
    assert alerts(client, manager_khi) == [] and alerts(client, hr) == []
    assert client.get(f"{API}/notifications/unread-count", headers=manager_lhr).json()["alerts"] == 1
    assert beat(client, cam["id"]).json()["cameras"][0]["status"] == "online"  # frames again


def test_offline_alert_reaches_managers_through_the_bell(client, admin, manager_lhr, clock):
    clock.set("2026-12-16 10:00")
    cam, _ = camera(client, admin)
    beat(client, cam["id"])
    clock.set("2026-12-16 10:03")
    # the manager's app only polls the counter; that is enough to notice the camera went offline
    assert client.get(f"{API}/notifications/unread-count", headers=manager_lhr).json()["alerts"] == 1


def test_degraded_when_frame_rate_below_half_for_two_minutes(client, admin, clock):
    cam, _ = camera(client, admin)
    clock.set("2026-12-16 10:00")
    assert beat(client, cam["id"], frames=20).json()["cameras"][0]["status"] == "online"  # low for 1 minute only
    clock.set("2026-12-16 10:01")
    assert beat(client, cam["id"], frames=20).json()["cameras"][0]["status"] == "degraded"  # low since 09:59
    clock.set("2026-12-16 10:02")
    assert beat(client, cam["id"], frames=59).json()["cameras"][0]["status"] == "online"
    # a 5-second interval expects 0.2 frames per second
    client.patch(f"{API}/cameras/{cam['id']}", json={"frame_interval_seconds": 5}, headers=admin)
    for minute in ("10:03", "10:04", "10:05"):
        clock.set(f"2026-12-16 {minute}")
        assert beat(client, cam["id"], frames=12).json()["cameras"][0]["status"] == "online"


def test_posture_results_keep_a_camera_online(client, admin, employee, clock):
    clock.set("2026-12-16 10:00")
    cam, zones = camera(client, admin)
    client.post(f"{API}/ai/posture-events", json={"events": [{"camera_id": cam["id"], "posture": "good", "confidence": 0.9}]}, headers=AI)
    # posture results use the real clock, so the camera was seen "now" in real time: it is not offline
    assert client.get(f"{API}/cameras/{cam['id']}", headers=admin).json()["last_seen_at"] is not None


# ------------------------------------------------------------------ CAMR-07


def test_live_view_is_logged_and_limited_to_admin_and_branch_manager(client, admin, manager_lhr, manager_khi, hr, employee, monkeypatch):
    cam, _ = camera(client, admin)
    url = f"{API}/cameras/{cam['id']}/live-view"
    started = client.post(url, headers=manager_lhr)
    assert started.status_code == 201, started.text
    view = started.json()
    assert view["mode"] == "unavailable" and "simulated camera" in view["message"]
    assert client.post(url, headers=manager_khi).status_code == 403
    assert client.post(url, headers=hr).status_code == 403
    assert client.post(url, headers=employee).status_code == 403

    ended = client.post(f"{url}/{view['view_id']}/end", headers=manager_lhr)
    assert ended.status_code == 200 and ended.json()["duration_seconds"] is not None and ended.json()["user_name"] == "Usman Tariq"
    assert client.post(f"{url}/{view['view_id']}/end", headers=admin).status_code == 404  # not the admin's view

    monkeypatch.setattr(settings, "simulated_video_base_url", "https://videos.example.com/demo/")
    played = client.post(url, headers=admin).json()
    assert played["mode"] == "simulated" and played["playback_url"] == "https://videos.example.com/demo/pexels_03_working_thinking.mp4"

    log = client.get(f"{API}/camera-views?camera_id={cam['id']}", headers=admin).json()
    assert log["total"] == 2 and {v["user_name"] for v in log["items"]} == {"Usman Tariq", "Ali Raza"}
    assert client.get(f"{API}/camera-views", headers=manager_lhr).status_code == 403
    audit = client.get(f"{API}/audit-logs?action=camera_live_view", headers=admin).json()
    assert audit["total"] == 2


def test_rtsp_live_view_uses_the_relay_and_never_the_password(client, admin, monkeypatch):
    branch = next(b for b in client.get(f"{API}/branches", headers=admin).json() if b["code"] == "LHR")
    body = {"branch_id": branch["id"], "name": "Door cam", "source_type": "rtsp", "stream_url": "rtsp://cam:Secret123@192.168.1.50:554/live"}
    cam = client.post(f"{API}/cameras", json=body, headers=admin).json()
    without = client.post(f"{API}/cameras/{cam['id']}/live-view", headers=admin).json()
    assert without["mode"] == "unavailable" and "MediaMTX" in without["message"]
    monkeypatch.setattr(settings, "media_relay_url", "https://relay.example.com")
    relay = client.post(f"{API}/cameras/{cam['id']}/live-view", headers=admin).json()
    assert relay["mode"] == "relay" and relay["playback_url"] == f"https://relay.example.com/cam-{cam['id']}/index.m3u8"
    assert "Secret123" not in str(relay)


# ------------------------------------------------------------------ ATND-06


def test_headcount_from_entry_exit_zones(client, admin, manager_lhr, manager_khi, hr, employee, clock):
    clock.set("2026-12-16 10:00")
    cam, zones = camera(client, admin)
    counts = [
        {"camera_id": cam["id"], "zone_id": zones["Main door"]["id"], "entered": 7, "exited": 1, "captured_at": "2026-12-16T09:30"},
        {"camera_id": cam["id"], "zone_id": zones["Main door"]["id"], "entered": 2, "exited": 3, "captured_at": "2026-12-16T09:59"},
        {"camera_id": cam["id"], "zone_id": zones["Server room"]["id"], "entered": 1, "exited": 0},  # restricted zone
        {"camera_id": cam["id"], "zone_id": zones["Seat 1"]["id"], "entered": 1, "exited": 0},  # seat zone
    ]
    result = client.post(f"{API}/ai/zone-counts", json={"counts": counts}, headers=AI).json()
    assert result == {"stored": 2, "skipped": 2}

    lahore = next(b for b in client.get(f"{API}/headcount", headers=manager_lhr).json()["branches"])
    assert (lahore["entered"], lahore["exited"], lahore["inside"]) == (9, 4, 5)
    assert lahore["zones"][0]["zone_name"] == "Main door" and lahore["last_update"].endswith("Z")
    karachi = client.get(f"{API}/headcount", headers=manager_khi).json()["branches"]
    assert [(b["branch_name"], b["inside"]) for b in karachi] == [("Karachi Branch", 0)]
    assert client.get(f"{API}/headcount", headers=hr).status_code == 200
    assert client.get(f"{API}/headcount", headers=employee).status_code == 403
    assert client.get(f"{API}/headcount?date=2026-12-15", headers=manager_lhr).json()["branches"][0]["entered"] == 0
