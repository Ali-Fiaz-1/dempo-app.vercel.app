"""ATND-01 shifts and ATND-08 holidays, plus the employee's shift."""

from tests.conftest import auth_headers
from tests.helpers import API, branch_id, find_employee

SHIFT = {"name": "Evening", "start_time": "14:00:00", "end_time": "22:00:00", "grace_minutes": 10, "break_allowance_minutes": 45}


def make_shift(client, headers, code="KHI", **overrides):
    # the branch id is looked up with an admin login, so users who may not list branches still get a real id to try
    admin_headers = auth_headers(client, "admin@dempo.test")
    return client.post(f"{API}/shifts", json={**SHIFT, "branch_id": branch_id(client, admin_headers, code), **overrides}, headers=headers)


# ------------------------------------------------------------------ shifts


def test_every_branch_has_a_demo_shift_and_employees_use_it(client, admin):
    shifts = client.get(f"{API}/shifts", headers=admin).json()
    assert sorted(s["name"] for s in shifts) == ["General", "General", "General"]
    assert all(s["employee_count"] > 0 for s in shifts)
    assert find_employee(client, admin, "employee@dempo.test")["shift"]["name"] == "General"


def test_admin_and_hr_create_shifts(client, admin, hr):
    created = make_shift(client, admin)
    assert created.status_code == 201, created.text
    assert created.json()["grace_minutes"] == 10 and created.json()["employee_count"] == 0
    assert make_shift(client, admin).status_code == 409  # same name in the branch
    assert make_shift(client, hr, code="ISB", name="Night shift").status_code == 201


def test_shift_validation(client, admin):
    assert make_shift(client, admin, start_time="18:00:00", end_time="09:00:00").status_code == 422
    assert make_shift(client, admin, grace_minutes=500).status_code == 422
    assert make_shift(client, admin, name="x").status_code == 422


def test_shift_access_by_role(client, admin, manager_lhr, employee):
    assert make_shift(client, manager_lhr, code="LHR").status_code == 403
    assert make_shift(client, employee, code="LHR").status_code == 403
    own = client.get(f"{API}/shifts", headers=manager_lhr).json()
    assert len(own) == 1 and own[0]["branch_id"] == branch_id(client, manager_lhr, "LHR")  # only their branch
    assert client.get(f"{API}/shifts", headers=employee).status_code == 200  # employees can see their branch's shifts


def test_edit_and_delete_shift(client, admin):
    shift = make_shift(client, admin).json()
    edited = client.patch(f"{API}/shifts/{shift['id']}", json={"grace_minutes": 20}, headers=admin)
    assert edited.status_code == 200 and edited.json()["grace_minutes"] == 20
    assert client.patch(f"{API}/shifts/{shift['id']}", json={"start_time": "23:00:00"}, headers=admin).status_code == 422
    assert client.delete(f"{API}/shifts/{shift['id']}", headers=admin).status_code == 204

    general = next(s for s in client.get(f"{API}/shifts", headers=admin).json() if s["employee_count"])
    assert client.delete(f"{API}/shifts/{general['id']}", headers=admin).status_code == 409  # still in use


# ------------------------------------------------------------------ employee shift


def test_employee_shift_must_belong_to_the_employees_branch(client, admin, hr):
    evening_khi = make_shift(client, admin, code="KHI").json()
    saad = find_employee(client, hr, "saad.qureshi@dempo.test")  # works in Karachi
    ok = client.patch(f"{API}/employees/{saad['id']}", json={"shift_id": evening_khi["id"]}, headers=hr)
    assert ok.status_code == 200 and ok.json()["shift"]["name"] == "Evening"

    hira = find_employee(client, hr, "employee@dempo.test")  # works in Lahore
    assert client.patch(f"{API}/employees/{hira['id']}", json={"shift_id": evening_khi["id"]}, headers=hr).status_code == 422


def test_moving_branch_clears_the_old_shift(client, hr):
    isb = branch_id(client, hr, "ISB")
    hira = find_employee(client, hr, "employee@dempo.test")
    moved = client.patch(f"{API}/employees/{hira['id']}", json={"branch_id": isb, "department_id": None}, headers=hr)
    assert moved.status_code == 200 and moved.json()["shift"] is None
    new_shift = next(s for s in client.get(f"{API}/shifts?branch_id={isb}", headers=hr).json())
    assert client.patch(f"{API}/employees/{hira['id']}", json={"shift_id": new_shift["id"]}, headers=hr).json()["shift"]["name"] == "General"


def test_new_employee_can_get_a_shift(client, hr):
    lhr = branch_id(client, hr, "LHR")
    shift = client.get(f"{API}/shifts?branch_id={lhr}", headers=hr).json()[0]
    body = {"full_name": "Shifted Person", "email": "shifted@dempo.test", "branch_id": lhr, "shift_id": shift["id"]}
    created = client.post(f"{API}/employees", json=body, headers=hr)
    assert created.status_code == 201 and created.json()["shift"]["id"] == shift["id"]


# ------------------------------------------------------------------ holidays


def test_seeded_holidays_by_year(client, admin):
    in_2027 = client.get(f"{API}/holidays?year=2027", headers=admin).json()
    assert [h["name"] for h in in_2027] == [
        "Kashmir Solidarity Day", "Pakistan Day", "Labour Day", "Independence Day",
    ]
    assert [h["holiday_date"] for h in in_2027] == sorted(h["holiday_date"] for h in in_2027)
    assert client.get(f"{API}/holidays?year=2026", headers=admin).json()[0]["name"] == "Quaid-e-Azam Day"


def test_add_and_remove_branch_holiday(client, admin, hr):
    khi = branch_id(client, admin, "KHI")
    body = {"holiday_date": "2027-06-15", "name": "Karachi local holiday", "branch_id": khi}
    created = client.post(f"{API}/holidays", json=body, headers=hr)
    assert created.status_code == 201, created.text
    assert client.post(f"{API}/holidays", json=body, headers=admin).status_code == 409  # one holiday per date and branch
    assert client.post(f"{API}/holidays", json={**body, "branch_id": None}, headers=admin).status_code == 201  # company-wide, same date

    assert any(h["name"] == "Karachi local holiday" for h in client.get(f"{API}/holidays?year=2027&branch_id={khi}", headers=admin).json())
    assert client.delete(f"{API}/holidays/{created.json()['id']}", headers=hr).status_code == 204
    assert client.delete(f"{API}/holidays/{created.json()['id']}", headers=hr).status_code == 404


def test_holiday_visibility_and_permissions(client, admin, manager_lhr, employee):
    khi = branch_id(client, admin, "KHI")
    client.post(f"{API}/holidays", json={"holiday_date": "2027-06-15", "name": "Karachi only", "branch_id": khi}, headers=admin)
    names = [h["name"] for h in client.get(f"{API}/holidays?year=2027", headers=manager_lhr).json()]
    assert "Karachi only" not in names and "Labour Day" in names  # Lahore sees company-wide holidays only
    assert client.post(f"{API}/holidays", json={"holiday_date": "2027-07-01", "name": "No way"}, headers=manager_lhr).status_code == 403
    assert client.get(f"{API}/holidays?year=2027", headers=employee).status_code == 200
    assert client.get(f"{API}/holidays?year=1990", headers=admin).status_code == 422
