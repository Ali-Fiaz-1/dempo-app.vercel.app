"""AUTH-10: roles, permission checkboxes and custom roles."""

from tests.conftest import login
from tests.helpers import API, bearer, branch_id, find_user, last_token


def roles_by_key(client, headers):
    return {r["key"]: r for r in client.get(f"{API}/roles", headers=headers).json()}


def test_roles_and_permission_list(client, admin, hr, employee):
    roles = roles_by_key(client, admin)
    assert set(roles) == {"super_admin", "branch_manager", "hr_manager", "employee"}
    assert roles["employee"]["user_count"] == 1
    assert "users.view" in roles["hr_manager"]["permissions"]  # new permissions reach the built-in roles
    groups = {g["area"]: g["permissions"] for g in client.get(f"{API}/roles/permissions", headers=admin).json()}
    assert "users.manage" in groups["users"] and "cameras.view" in groups["cameras"]
    assert client.get(f"{API}/roles", headers=hr).status_code == 200  # HR needs the list to create accounts
    assert client.get(f"{API}/roles", headers=employee).status_code == 403


def test_create_custom_role(client, admin, hr):
    body = {"name": "Auditor", "description": "Reads the audit log", "scope": "all", "permissions": ["audit.view", "users.view"]}
    created = client.post(f"{API}/roles", json=body, headers=admin)
    assert created.status_code == 201, created.text
    role = created.json()
    assert role["key"] == "auditor" and role["is_system"] is False and role["permissions"] == ["audit.view", "users.view"]
    assert client.post(f"{API}/roles", json=body, headers=admin).status_code == 409
    assert client.post(f"{API}/roles", json={**body, "name": "Bad"}, headers=admin).status_code == 201
    assert client.post(f"{API}/roles", json={"name": "Typos", "permissions": ["not.real"]}, headers=admin).status_code == 422
    assert client.post(f"{API}/roles", json=body, headers=hr).status_code == 403  # only the Super Admin


def test_custom_role_can_be_assigned_and_works(client, admin):
    role = client.post(
        f"{API}/roles", json={"name": "Auditor", "scope": "all", "permissions": ["audit.view"]}, headers=admin
    ).json()
    made = client.post(
        f"{API}/users",
        json={"email": "audit@dempo.test", "full_name": "Audit Person", "role_key": role["key"], "branch_id": branch_id(client, admin, "LHR")},
        headers=admin,
    )
    assert made.status_code == 201, made.text
    client.post(f"{API}/auth/reset-password", json={"token": last_token(), "new_password": "Audit@Pass99"})
    session = login(client, "audit@dempo.test", "Audit@Pass99").json()
    headers = bearer(session["access_token"])
    assert client.get(f"{API}/audit-logs", headers=headers).status_code == 200
    assert client.get(f"{API}/users", headers=headers).status_code == 403


def test_changed_permissions_reach_users_at_their_next_token_refresh(client, admin):
    hr_role = roles_by_key(client, admin)["hr_manager"]
    session = login(client, "hr@dempo.test").json()
    assert "reports.view" in session["user"]["role"]["permissions"]

    kept = [p for p in hr_role["permissions"] if p != "reports.view"]
    changed = client.patch(f"{API}/roles/{hr_role['id']}", json={"permissions": kept}, headers=admin)
    assert changed.status_code == 200 and "reports.view" not in changed.json()["permissions"]

    # the old access token no longer works, a refresh gives a new one with the new permissions
    assert client.get(f"{API}/auth/me", headers=bearer(session["access_token"])).status_code == 401
    refreshed = client.post(f"{API}/auth/refresh", json={"refresh_token": session["refresh_token"]})
    assert refreshed.status_code == 200
    me = client.get(f"{API}/auth/me", headers=bearer(refreshed.json()["access_token"])).json()
    assert "reports.view" not in me["role"]["permissions"]


def test_built_in_role_rules(client, admin):
    roles = roles_by_key(client, admin)
    superadmin, manager = roles["super_admin"], roles["branch_manager"]
    assert client.patch(f"{API}/roles/{superadmin['id']}", json={"permissions": ["audit.view"]}, headers=admin).status_code == 400
    assert client.patch(f"{API}/roles/{manager['id']}", json={"name": "Boss"}, headers=admin).status_code == 400
    assert client.patch(f"{API}/roles/{manager['id']}", json={"scope": "all"}, headers=admin).status_code == 400
    assert client.delete(f"{API}/roles/{manager['id']}", headers=admin).status_code == 400
    assert client.patch(f"{API}/roles/{manager['id']}", json={"permissions": ["not.real"]}, headers=admin).status_code == 422


def test_custom_role_edit_and_delete(client, admin):
    role = client.post(f"{API}/roles", json={"name": "Temp Role", "permissions": ["tasks.self"]}, headers=admin).json()
    renamed = client.patch(f"{API}/roles/{role['id']}", json={"name": "Temp Role 2", "scope": "branch"}, headers=admin)
    assert renamed.status_code == 200 and renamed.json()["scope"] == "branch" and renamed.json()["key"] == "temp_role"

    target = find_user(client, admin, "employee@dempo.test")
    client.patch(f"{API}/users/{target['id']}", json={"role_key": "temp_role"}, headers=admin)
    assert client.delete(f"{API}/roles/{role['id']}", headers=admin).status_code == 409  # still in use
    client.patch(f"{API}/users/{target['id']}", json={"role_key": "employee"}, headers=admin)
    assert client.delete(f"{API}/roles/{role['id']}", headers=admin).status_code == 204
    assert client.get(f"{API}/roles", headers=admin).json().__len__() == 4
