"""POST-04: AI threshold profiles, edited by the Super Admin and assigned to departments and positions."""

import pytest

from app.core.config import settings
from tests.helpers import API

URL = f"{API}/threshold-profiles"
AI = {"Authorization": "Bearer test-service-token-123"}


@pytest.fixture(autouse=True)
def service_token(monkeypatch):
    monkeypatch.setattr(settings, "ai_service_token", "test-service-token-123")


def profiles(client, admin):
    return {p["name"]: p for p in client.get(URL, headers=admin).json()}


def hira_profile(client):
    """The profile the AI service gets for Hira Javed's seat (Flutter Developer, Engineering, Lahore)."""
    for camera in client.get(f"{API}/ai/cameras", headers=AI).json():
        for zone in camera["zones"]:
            if zone["profile"] is not None and zone["name"] == "Seat 1" and camera["name"] == "Lahore office floor":
                return zone["profile"]
    raise AssertionError("no Lahore seat 1")


def test_three_starting_profiles_with_desk_as_the_annex_b_default(client, admin):
    p = profiles(client, admin)
    assert set(p) == {"Desk", "Call centre", "Standing / Field"}
    desk = p["Desk"]
    assert desk["is_default"] and (desk["max_neck_deg"], desk["max_torso_lean_deg"], desk["max_shoulder_tilt_deg"]) == (30, 20, 10)
    assert (desk["movement_limit"], desk["idle_after_minutes"], desk["inactive_after_minutes"]) == (0.03, 3, 15)
    assert desk["employee_count"] > 0 and p["Call centre"]["employee_count"] == 0


def test_only_the_super_admin_manages_profiles(client, hr, manager_lhr, employee):
    for headers in (hr, manager_lhr, employee):
        assert client.get(URL, headers=headers).status_code == 403
        assert client.post(URL, json={"name": "Mine"}, headers=headers).status_code == 403


def test_seats_get_the_default_and_a_change_reaches_the_ai(client, admin):
    assert hira_profile(client)["name"] == "Desk"
    desk = profiles(client, admin)["Desk"]
    r = client.patch(f"{URL}/{desk['id']}", json={"max_neck_deg": 40, "movement_limit": 0.05}, headers=admin)
    assert r.status_code == 200 and r.json()["max_neck_deg"] == 40
    assert (hira_profile(client)["max_neck_deg"], hira_profile(client)["movement_limit"]) == (40, 0.05)
    log = client.get(f"{API}/audit-logs", params={"action": "threshold_profile_updated"}, headers=admin).json()
    items = log["items"] if isinstance(log, dict) else log
    assert items and items[0]["details"]["changed"]["max_neck_deg"] == [30, 40]


def test_department_then_position_decide_the_profile(client, admin):
    p = profiles(client, admin)
    options = client.get(f"{URL}/options", headers=admin).json()
    assert "Flutter Developer" in options["positions"]
    engineering = [d["id"] for d in options["departments"] if d["name"] == "Engineering"]
    r = client.patch(f"{URL}/{p['Call centre']['id']}", json={"department_ids": engineering}, headers=admin)
    assert r.status_code == 200 and set(r.json()["department_ids"]) == set(engineering)
    assert hira_profile(client)["name"] == "Call centre"
    r = client.patch(f"{URL}/{p['Standing / Field']['id']}", json={"positions": ["  flutter   developer "]}, headers=admin)
    assert r.json()["positions"] == ["flutter developer"]
    assert hira_profile(client)["name"] == "Standing / Field"  # the position wins over the department
    clash = client.patch(f"{URL}/{p['Desk']['id']}", json={"positions": ["Flutter Developer"]}, headers=admin)
    assert clash.status_code == 409


def test_create_set_default_and_delete(client, admin):
    r = client.post(URL, json={"name": "Warehouse", "max_torso_lean_deg": 35, "positions": ["Picker"]}, headers=admin)
    assert r.status_code == 201 and not r.json()["is_default"] and r.json()["max_neck_deg"] == 30
    new = r.json()
    assert client.post(URL, json={"name": "Warehouse"}, headers=admin).status_code == 409
    assert client.post(URL, json={"name": "Bad", "idle_after_minutes": 10, "inactive_after_minutes": 5}, headers=admin).status_code == 422
    assert client.post(URL, json={"name": "Bad", "max_neck_deg": 100}, headers=admin).status_code == 422
    assert client.patch(f"{URL}/{new['id']}", json={"is_default": True}, headers=admin).json()["is_default"]
    p = profiles(client, admin)
    assert not p["Desk"]["is_default"] and hira_profile(client)["name"] == "Warehouse"
    assert client.delete(f"{URL}/{new['id']}", headers=admin).status_code == 422  # the default cannot go
    assert client.patch(f"{URL}/{p['Desk']['id']}", json={"is_default": True}, headers=admin).status_code == 200
    assert client.delete(f"{URL}/{new['id']}", headers=admin).status_code == 204
    assert "Warehouse" not in profiles(client, admin)
