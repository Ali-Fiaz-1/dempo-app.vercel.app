"""CAMR-01 cameras and connection test, CAMR-02 zones, CAMR-05 frame interval, CAMR-08 seat assignment."""

from sqlalchemy import select

from app.api.routes import cameras as camera_routes
from app.models import Camera
from tests.helpers import API, branch_id, find_employee

SQUARE = [[0.1, 0.1], [0.4, 0.1], [0.4, 0.5], [0.1, 0.5]]


def rtsp_camera(client, headers, code="KHI", **overrides):
    body = {
        "branch_id": branch_id(client, headers, code), "name": "Reception camera", "source_type": "rtsp",
        "stream_url": "rtsp://viewer:topsecret@192.168.1.50:554/stream1",
    }
    return client.post(f"{API}/cameras", json={**body, **overrides}, headers=headers)


def lahore_camera(client, headers):
    return next(c for c in client.get(f"{API}/cameras", headers=headers).json() if c["name"] == "Lahore office floor")


def add_zone(client, headers, camera_id, **overrides):
    body = {"name": "New zone", "zone_type": "work_seat", "polygon": SQUARE}
    return client.post(f"{API}/cameras/{camera_id}/zones", json={**body, **overrides}, headers=headers)


# ------------------------------------------------------------------ cameras (CAMR-01, CAMR-05)


def test_demo_cameras_and_who_can_see_them(client, admin, manager_lhr, hr, employee):
    cameras = client.get(f"{API}/cameras", headers=admin).json()
    assert len(cameras) == 3 and all(c["source_type"] == "simulated" for c in cameras)
    own = client.get(f"{API}/cameras", headers=manager_lhr).json()
    assert [c["name"] for c in own] == ["Lahore office floor"]  # a branch manager sees only their branch
    assert client.get(f"{API}/cameras", headers=hr).status_code == 403
    assert client.get(f"{API}/cameras", headers=employee).status_code == 403


def test_register_ip_camera_and_hide_its_password(client, admin, db_session):
    created = rtsp_camera(client, admin)
    assert created.status_code == 201, created.text
    camera = created.json()
    assert camera["stream_url"] == "rtsp://viewer:***@192.168.1.50:554/stream1"  # the password is never sent back
    assert camera["frame_interval_seconds"] == 1 and camera["status"] == "offline"
    with db_session() as db:
        stored = db.scalar(select(Camera).where(Camera.name == "Reception camera")).stream_url_encrypted
    assert "topsecret" not in stored and "192.168" not in stored  # stored encrypted
    assert client.get(f"{API}/cameras/{camera['id']}", headers=admin).json()["stream_url"].endswith("/stream1")


def test_register_simulated_camera(client, admin):
    body = {"branch_id": branch_id(client, admin, "KHI"), "name": "Demo camera", "source_type": "simulated", "simulated_source": "office.mp4"}
    created = client.post(f"{API}/cameras", json=body, headers=admin)
    assert created.status_code == 201 and created.json()["simulated_source"] == "office.mp4"


def test_camera_validation(client, admin):
    assert rtsp_camera(client, admin, stream_url="http://example.com/video").status_code == 422
    assert rtsp_camera(client, admin, stream_url=None).status_code == 422
    assert rtsp_camera(client, admin, frame_interval_seconds=11).status_code == 422  # CAMR-05: 1 to 10 seconds
    assert rtsp_camera(client, admin, frame_interval_seconds=0).status_code == 422
    sim = {"branch_id": branch_id(client, admin, "KHI"), "name": "Sim", "source_type": "simulated"}
    assert client.post(f"{API}/cameras", json=sim, headers=admin).status_code == 422
    assert client.post(f"{API}/cameras", json={**sim, "simulated_source": "../../etc/passwd"}, headers=admin).status_code == 422
    assert client.post(f"{API}/cameras", json={**sim, "simulated_source": "movie.exe"}, headers=admin).status_code == 422


def test_only_super_admin_manages_cameras(client, admin, manager_lhr, hr):
    assert rtsp_camera(client, manager_lhr, code="LHR").status_code == 403
    assert rtsp_camera(client, hr).status_code == 403
    assert rtsp_camera(client, admin).status_code == 201
    assert rtsp_camera(client, admin).status_code == 409  # same name in the branch


def test_change_frame_interval_and_address(client, admin):
    camera = rtsp_camera(client, admin).json()
    changed = client.patch(f"{API}/cameras/{camera['id']}", json={"frame_interval_seconds": 5, "stream_url": "rtsp://10.0.0.9/live"}, headers=admin)
    assert changed.status_code == 200
    assert changed.json()["frame_interval_seconds"] == 5 and changed.json()["stream_url"] == "rtsp://10.0.0.9/live"
    assert client.patch(f"{API}/cameras/{camera['id']}", json={"frame_interval_seconds": 99}, headers=admin).status_code == 422
    sim = lahore_camera(client, admin)
    assert client.patch(f"{API}/cameras/{sim['id']}", json={"stream_url": "rtsp://10.0.0.9/live"}, headers=admin).status_code == 422


def test_connection_test(client, admin, monkeypatch):
    camera = rtsp_camera(client, admin).json()
    monkeypatch.setattr(camera_routes, "tcp_probe", lambda host, port, timeout=3.0: (True, f"Reached {host}:{port}."))
    ok = client.post(f"{API}/cameras/{camera['id']}/test", headers=admin).json()
    assert ok == {"ok": True, "message": "Reached 192.168.1.50:554.", "status": "online"}
    assert client.get(f"{API}/cameras/{camera['id']}", headers=admin).json()["status"] == "online"

    monkeypatch.setattr(camera_routes, "tcp_probe", lambda host, port, timeout=3.0: (False, "Could not connect."))
    # an office-only address (192.168.x.x): a failure says nothing about the camera, so the status is kept and the message explains why
    failed = client.post(f"{API}/cameras/{camera['id']}/test", headers=admin).json()
    assert failed["ok"] is False and failed["status"] == "online" and "AI program" in failed["message"]
    assert "dempo_ai.check" in client.get(f"{API}/cameras/{camera['id']}", headers=admin).json()["last_test_message"]
    # a public address that cannot be reached really is offline
    public = client.patch(f"{API}/cameras/{camera['id']}", json={"stream_url": "rtsp://user:pw@cam.example.com:554/s1"}, headers=admin)
    assert public.status_code == 200
    down = client.post(f"{API}/cameras/{camera['id']}/test", headers=admin).json()
    assert down["ok"] is False and down["status"] == "offline" and down["message"] == "Could not connect."

    simulated = client.post(f"{API}/cameras/{lahore_camera(client, admin)['id']}/test", headers=admin).json()
    assert simulated["ok"] is True and "in a loop" in simulated["message"]


def test_connection_test_refuses_metadata_addresses():
    ok, message = camera_routes.tcp_probe("169.254.169.254", 80)
    assert ok is False and "not allowed" in message


def test_delete_camera_removes_its_zones(client, admin):
    camera = rtsp_camera(client, admin).json()
    zone = add_zone(client, admin, camera["id"]).json()
    assert client.delete(f"{API}/cameras/{camera['id']}", headers=admin).status_code == 204
    assert client.get(f"{API}/cameras/{camera['id']}", headers=admin).status_code == 404
    assert client.patch(f"{API}/cameras/zones/{zone['id']}", json={"name": "Gone"}, headers=admin).status_code == 404


# ------------------------------------------------------------------ zones (CAMR-02)


def test_seeded_zones_show_seats_and_shared_areas(client, admin):
    camera = client.get(f"{API}/cameras/{lahore_camera(client, admin)['id']}", headers=admin).json()
    by_name = {z["name"]: z for z in camera["zones"]}
    assert set(by_name) == {"Seat 1", "Seat 2", "Main door", "Server room"}
    assert by_name["Seat 1"]["employee"]["full_name"] == "Hira Javed"
    assert by_name["Main door"]["zone_type"] == "entry_exit" and by_name["Main door"]["employee"] is None
    assert by_name["Server room"]["zone_type"] == "restricted"


def test_zone_polygon_validation(client, admin):
    camera = rtsp_camera(client, admin).json()["id"]
    assert add_zone(client, admin, camera, polygon=[[0.1, 0.1], [0.5, 0.5]]).status_code == 422  # only 2 points
    assert add_zone(client, admin, camera, polygon=[[0.1, 0.1], [0.5, 0.5], [1.5, 0.2]]).status_code == 422  # outside the frame
    assert add_zone(client, admin, camera, polygon=[[0.1, 0.1], [0.5], [0.3, 0.2]]).status_code == 422
    assert add_zone(client, admin, camera, zone_type="kitchen").status_code == 422
    assert add_zone(client, admin, camera).status_code == 201
    assert add_zone(client, admin, camera).status_code == 409  # same zone name on the camera


def test_zone_access_by_branch(client, admin, manager_lhr):
    lhr = lahore_camera(client, admin)
    assert len(client.get(f"{API}/cameras/{lhr['id']}/zones", headers=manager_lhr).json()) == 4
    khi = rtsp_camera(client, admin).json()
    assert client.get(f"{API}/cameras/{khi['id']}/zones", headers=manager_lhr).status_code == 403
    assert client.get(f"{API}/cameras/{khi['id']}", headers=manager_lhr).status_code == 403
    assert add_zone(client, manager_lhr, lhr["id"], name="Sneaky").status_code == 403  # viewing is not editing


# ------------------------------------------------------------------ seats (CAMR-08)


def test_assign_employee_to_a_seat(client, admin):
    camera = lahore_camera(client, admin)
    fatima = find_employee(client, admin, "fatima.noor@dempo.test")
    seat = add_zone(client, admin, camera["id"], name="Seat 3", employee_id=fatima["id"])
    assert seat.status_code == 201, seat.text
    assert seat.json()["employee"]["full_name"] == "Fatima Noor"


def test_a_seat_has_one_employee(client, admin):
    camera = lahore_camera(client, admin)
    seat_1 = next(z for z in client.get(f"{API}/cameras/{camera['id']}/zones", headers=admin).json() if z["name"] == "Seat 1")
    fatima = find_employee(client, admin, "fatima.noor@dempo.test")
    refused = client.patch(f"{API}/cameras/zones/{seat_1['id']}", json={"employee_id": fatima["id"]}, headers=admin)
    assert refused.status_code == 409  # Seat 1 already belongs to Hira
    client.patch(f"{API}/cameras/zones/{seat_1['id']}", json={"employee_id": None}, headers=admin)  # free the seat
    moved = client.patch(f"{API}/cameras/zones/{seat_1['id']}", json={"employee_id": fatima["id"]}, headers=admin)
    assert moved.status_code == 200 and moved.json()["employee"]["full_name"] == "Fatima Noor"


def test_an_employee_has_one_seat(client, admin):
    camera = lahore_camera(client, admin)
    hira = find_employee(client, admin, "employee@dempo.test")  # already sits in Seat 1
    again = add_zone(client, admin, camera["id"], name="Seat 4", employee_id=hira["id"])
    assert again.status_code == 409 and "already has a seat" in again.json()["detail"]
    zones = client.get(f"{API}/cameras/{camera['id']}/zones", headers=admin).json()
    seat_1 = next(z for z in zones if z["name"] == "Seat 1")
    renamed = client.patch(f"{API}/cameras/zones/{seat_1['id']}", json={"name": "Window seat"}, headers=admin)
    assert renamed.status_code == 200 and renamed.json()["employee"]["full_name"] == "Hira Javed"  # editing keeps the employee


def test_seat_rules_for_employee_and_zone_type(client, admin):
    camera = lahore_camera(client, admin)
    saad = find_employee(client, admin, "saad.qureshi@dempo.test")  # works in Karachi
    other_branch = add_zone(client, admin, camera["id"], name="Seat 5", employee_id=saad["id"])
    assert other_branch.status_code == 422 and "another branch" in other_branch.json()["detail"]
    fatima = find_employee(client, admin, "fatima.noor@dempo.test")
    assert add_zone(client, admin, camera["id"], name="Gate", zone_type="entry_exit", employee_id=fatima["id"]).status_code == 422
    assert add_zone(client, admin, camera["id"], name="Ghost seat", employee_id="00000000-0000-0000-0000-000000000000").status_code == 422


def test_deleting_a_zone_frees_the_seat(client, admin):
    camera = lahore_camera(client, admin)
    seat_1 = next(z for z in client.get(f"{API}/cameras/{camera['id']}/zones", headers=admin).json() if z["name"] == "Seat 1")
    assert client.delete(f"{API}/cameras/zones/{seat_1['id']}", headers=admin).status_code == 204
    hira = find_employee(client, admin, "employee@dempo.test")
    assert add_zone(client, admin, camera["id"], name="New seat", employee_id=hira["id"]).status_code == 201


def test_zone_picture_is_taken_on_request_only_and_expires(client, admin, hr, db_session, monkeypatch):
    import base64
    from datetime import timedelta

    from app.core.config import settings
    from app.core.timeutil import utcnow
    from app.models import CameraSnapshot

    monkeypatch.setattr(settings, "ai_service_token", "tok")
    svc = {"Authorization": "Bearer tok"}
    camera = rtsp_camera(client, admin).json()
    jpeg = base64.b64encode(b"\xff\xd8\xff\xe0" + b"x" * 400).decode()
    # nothing was asked for, so nothing is stored
    assert client.post(f"{API}/ai/camera-snapshot", json={"camera_id": camera["id"], "image_base64": jpeg}, headers=svc).status_code == 409
    assert client.get(f"{API}/cameras/{camera['id']}/snapshot", headers=admin).status_code == 404
    # only the Super Admin can ask
    assert client.post(f"{API}/cameras/{camera['id']}/snapshot/request", headers=hr).status_code == 403
    assert client.post(f"{API}/cameras/{camera['id']}/snapshot/request", headers=admin).status_code == 202
    listed = [c for c in client.get(f"{API}/ai/cameras", headers=svc).json() if c["id"] == camera["id"]][0]
    assert listed["snapshot_requested"] is True
    # the AI service delivers it; bad data is refused
    assert client.post(f"{API}/ai/camera-snapshot", json={"camera_id": camera["id"], "image_base64": base64.b64encode(b"not a jpeg" * 20).decode()}, headers=svc).status_code == 422
    assert client.post(f"{API}/ai/camera-snapshot", json={"camera_id": camera["id"], "image_base64": jpeg}, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post(f"{API}/ai/camera-snapshot", json={"camera_id": camera["id"], "image_base64": jpeg}, headers=svc).json() == {"stored": True}
    got = client.get(f"{API}/cameras/{camera['id']}/snapshot", headers=admin)
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg" and got.headers["cache-control"] == "no-store"
    assert got.content.startswith(b"\xff\xd8\xff")
    assert client.get(f"{API}/cameras/{camera['id']}/snapshot", headers=hr).status_code == 403  # HR has no camera permission
    # delivered, so the AI is not asked again
    assert [c for c in client.get(f"{API}/ai/cameras", headers=svc).json() if c["id"] == camera["id"]][0]["snapshot_requested"] is False
    # it expires after 24 hours
    with db_session() as db:
        shot = db.query(CameraSnapshot).one()
        shot.taken_at = utcnow() - timedelta(hours=25)
        db.commit()
    assert client.get(f"{API}/cameras/{camera['id']}/snapshot", headers=admin).status_code == 404
    with db_session() as db:
        assert db.query(CameraSnapshot).count() == 0
    # and can be deleted at once
    client.post(f"{API}/cameras/{camera['id']}/snapshot/request", headers=admin)
    client.post(f"{API}/ai/camera-snapshot", json={"camera_id": camera["id"], "image_base64": jpeg}, headers=svc)
    assert client.delete(f"{API}/cameras/{camera['id']}/snapshot", headers=admin).status_code == 204
    assert client.get(f"{API}/cameras/{camera['id']}/snapshot", headers=admin).status_code == 404
    assert utcnow()
