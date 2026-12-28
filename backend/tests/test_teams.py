"""Teams and the Team Lead role: a lead sees only the people of the teams they lead."""

from tests.helpers import API, activate, bearer, branch_id, find_employee


def _lead(client, admin, email="lead.one@dempo.test", branch="LHR"):
    made = client.post(
        f"{API}/users", json={"email": email, "full_name": "Lead One", "role_key": "team_lead", "branch_id": branch_id(client, admin, branch)}, headers=admin
    )
    assert made.status_code == 201, made.text
    session = activate(client, email, made.json()["temporary_password"], "Lead@Pass99").json()
    return made.json(), bearer(session["access_token"])


def _team(client, headers, lead_id, members, branch="LHR", name="Backend Team"):
    from tests.conftest import auth_headers

    where = branch_id(client, auth_headers(client, "admin@dempo.test"), branch)
    return client.post(
        f"{API}/teams",
        json={"name": name, "branch_id": where, "lead_user_id": lead_id, "member_ids": members},
        headers=headers,
    )


def test_team_lead_sees_only_their_own_team(client, admin):
    lead, lead_headers = _lead(client, admin)
    ahmed = find_employee(client, admin, "ahmed.hassan@dempo.test")
    fatima = find_employee(client, admin, "fatima.noor@dempo.test")
    made = _team(client, admin, lead["id"], [ahmed["id"]])
    assert made.status_code == 201, made.text
    assert made.json()["member_count"] == 1 and made.json()["lead"]["id"] == lead["id"]

    listed = client.get(f"{API}/employees?page_size=50", headers=lead_headers).json()
    emails = {e["email"] for e in listed["items"]}
    assert emails == {"ahmed.hassan@dempo.test"}
    assert "fatima.noor@dempo.test" not in emails  # same branch, not in the team
    assert client.get(f"{API}/employees/{fatima['id']}", headers=lead_headers).status_code == 404
    assert client.get(f"{API}/employees/{ahmed['id']}", headers=lead_headers).status_code == 200


def test_changing_members_changes_what_the_lead_sees(client, admin):
    lead, lead_headers = _lead(client, admin)
    ahmed = find_employee(client, admin, "ahmed.hassan@dempo.test")
    fatima = find_employee(client, admin, "fatima.noor@dempo.test")
    team = _team(client, admin, lead["id"], [ahmed["id"]]).json()
    changed = client.patch(f"{API}/teams/{team['id']}", json={"member_ids": [fatima["id"]]}, headers=admin)
    assert changed.status_code == 200 and [m["full_name"] for m in changed.json()["members"]] == ["Fatima Noor"]
    assert client.get(f"{API}/employees/{ahmed['id']}", headers=lead_headers).status_code == 404
    assert client.get(f"{API}/employees/{fatima['id']}", headers=lead_headers).status_code == 200
    off = client.patch(f"{API}/teams/{team['id']}", json={"is_active": False}, headers=admin)
    assert off.status_code == 200
    assert client.get(f"{API}/employees/{fatima['id']}", headers=lead_headers).status_code == 404  # an inactive team gives no access


def test_lead_can_read_their_team_but_not_change_or_create(client, admin):
    lead, lead_headers = _lead(client, admin)
    team = _team(client, admin, lead["id"], []).json()
    assert [t["id"] for t in client.get(f"{API}/teams", headers=lead_headers).json()] == [team["id"]]
    assert client.get(f"{API}/teams/{team['id']}", headers=lead_headers).status_code == 200
    assert client.patch(f"{API}/teams/{team['id']}", json={"name": "Renamed"}, headers=lead_headers).status_code == 403
    assert _team(client, lead_headers, lead["id"], [], name="Mine").status_code == 403


def test_branch_manager_manages_only_their_own_branch(client, admin):
    from tests.conftest import auth_headers

    manager = auth_headers(client, "manager.lahore@dempo.test")
    lead, _ = _lead(client, admin)
    assert _team(client, manager, lead["id"], [], branch="LHR").status_code == 201
    other, _ = _lead(client, admin, email="lead.khi@dempo.test", branch="KHI")
    assert _team(client, manager, other["id"], [], branch="KHI", name="Sales Team").status_code == 403


def test_team_rules(client, admin):
    lead, _ = _lead(client, admin)
    employee = find_employee(client, admin, "employee@dempo.test")
    employee_user = next(u for u in client.get(f"{API}/users?search=employee@dempo.test", headers=admin).json()["items"])
    assert _team(client, admin, employee_user["id"], []).status_code == 422  # a plain employee cannot lead
    khi = find_employee(client, admin, "saad.qureshi@dempo.test")
    assert _team(client, admin, lead["id"], [khi["id"]]).status_code == 422  # another branch
    assert _team(client, admin, lead["id"], [employee["id"]]).status_code == 201
    assert _team(client, admin, lead["id"], []).status_code == 409  # same name in the branch
    choices = client.get(f"{API}/teams/lead-choices?branch_id={branch_id(client, admin, 'LHR')}", headers=admin).json()
    assert lead["id"] in {c["id"] for c in choices}
    assert client.get(f"{API}/teams", headers=bearer(client_login_employee(client))).status_code == 403


def client_login_employee(client):
    from tests.conftest import login

    return login(client, "employee@dempo.test").json()["access_token"]


def test_lead_dashboard_counts_only_their_team(client, admin):
    lead, lead_headers = _lead(client, admin)
    ahmed = find_employee(client, admin, "ahmed.hassan@dempo.test")
    _team(client, admin, lead["id"], [ahmed["id"]])
    summary = client.get(f"{API}/dashboard/summary", headers=lead_headers).json()
    assert summary["scope"] == "team" and summary["total_employees"] == 1  # Ahmed only
