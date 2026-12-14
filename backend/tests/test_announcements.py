"""ANNC-01: create, edit and withdraw announcements; only the chosen audience sees them; expiry hides them."""

from tests.conftest import auth_headers
from tests.helpers import API, branch_id

ANNC = f"{API}/announcements"


def post(client, headers, **body):
    return client.post(ANNC, json={"title": "Team lunch", "body": "Friday at 1 pm", **body}, headers=headers)


def titles(client, headers):
    return [a["title"] for a in client.get(ANNC, headers=headers).json()]


def role_id(client, admin, key):
    return next(r["id"] for r in client.get(f"{API}/roles", headers=admin).json() if r["key"] == key)


def test_hr_announces_to_all_and_withdraws(client, hr, employee, manager_khi):
    created = post(client, hr, title="Eid holidays")
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["audience"] == "all" and item["status"] == "active" and item["created_by"]["full_name"] == "Sana Malik"
    assert titles(client, employee) == ["Eid holidays"] and titles(client, manager_khi) == ["Eid holidays"]
    note = [n for n in client.get(f"{API}/notifications", headers=employee).json()["items"] if n["kind"] == "announcement"]
    assert len(note) == 1 and note[0]["title"] == "Eid holidays"

    edited = client.patch(f"{ANNC}/{item['id']}", json={"title": "Eid holidays (updated)"}, headers=hr)
    assert edited.status_code == 200 and titles(client, employee) == ["Eid holidays (updated)"]
    withdrawn = client.post(f"{ANNC}/{item['id']}/withdraw", headers=hr)
    assert withdrawn.json()["status"] == "withdrawn" and withdrawn.json()["withdrawn_at"]
    assert titles(client, employee) == []
    assert not [n for n in client.get(f"{API}/notifications", headers=employee).json()["items"] if n["kind"] == "announcement"]
    assert client.patch(f"{ANNC}/{item['id']}", json={"title": "Back"}, headers=hr).status_code == 409


def test_branch_manager_only_own_branch(client, admin, manager_lhr, manager_khi, employee):
    lhr, khi = branch_id(client, admin, "LHR"), branch_id(client, admin, "KHI")
    assert post(client, manager_lhr).status_code == 403  # audience all
    assert post(client, manager_lhr, audience="branch", branch_id=khi).status_code == 403
    assert post(client, manager_lhr, audience="branch").status_code == 422  # branch missing
    own = post(client, manager_lhr, audience="branch", branch_id=lhr)
    assert own.status_code == 201 and own.json()["branch"]["name"]
    assert titles(client, employee) == ["Team lunch"] and titles(client, manager_khi) == []

    by_admin = post(client, admin, title="Company news").json()
    assert client.patch(f"{ANNC}/{by_admin['id']}", json={"title": "Mine"}, headers=manager_lhr).status_code == 404
    assert [a["title"] for a in client.get(f"{ANNC}/manage", headers=manager_lhr).json()["items"]] == ["Team lunch"]
    assert client.get(f"{ANNC}/manage", headers=admin).json()["total"] == 2
    assert post(client, employee).status_code == 403


def test_role_audience(client, admin, hr, employee, manager_lhr):
    created = post(client, hr, title="For employees", audience="role", role_id=role_id(client, admin, "employee"))
    assert created.status_code == 201 and created.json()["role"]["name"] == "Employee"
    assert titles(client, employee) == ["For employees"] and titles(client, manager_lhr) == []
    assert post(client, hr, audience="role").status_code == 422  # role missing
    # a Branch Manager's role announcement is limited to their branch automatically
    scoped = post(client, manager_lhr, title="LHR managers", audience="role", role_id=role_id(client, admin, "branch_manager")).json()
    assert scoped["branch"] is not None
    assert titles(client, manager_lhr) == ["LHR managers"]
    assert titles(client, auth_headers(client, "manager.karachi@dempo.test")) == []


def test_expiry_hides_announcement(client, hr, employee, clock):
    clock.set("2026-12-16 10:00")
    assert post(client, hr, expires_at="2026-12-16T09:00").status_code == 422  # already past
    item = post(client, hr, expires_at="2026-12-16T12:00").json()
    assert item["expires_at"] == "2026-12-16T07:00:00Z" and titles(client, employee) == ["Team lunch"]
    clock.set("2026-12-16 12:01")
    assert titles(client, employee) == []
    assert client.get(f"{ANNC}/manage", headers=hr).json()["items"][0]["status"] == "expired"
    assert not [n for n in client.get(f"{API}/notifications", headers=employee).json()["items"] if n["kind"] == "announcement"]
