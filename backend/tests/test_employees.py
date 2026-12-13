"""EMPL-01, EMPL-02 and role/branch scope on employee data."""

from sqlalchemy import select

from app.models import Employee


def _branch_id(client, headers, code):
    return next(b["id"] for b in client.get("/api/v1/branches", headers=headers).json() if b["code"] == code)


def _dept_id(client, headers, branch_id, name):
    return next(d["id"] for d in client.get(f"/api/v1/departments?branch_id={branch_id}", headers=headers).json() if d["name"] == name)


def test_list_with_pagination_and_total(client, admin):
    page = client.get("/api/v1/employees?page_size=10", headers=admin).json()
    assert page["total"] == 24
    assert len(page["items"]) == 10
    second = client.get("/api/v1/employees?page=3&page_size=10", headers=admin).json()
    assert len(second["items"]) == 4
    assert client.get("/api/v1/employees?page_size=25", headers=admin).status_code == 200
    assert client.get("/api/v1/employees?page_size=30", headers=admin).status_code == 422


def test_search_and_filters(client, admin):
    by_name = client.get("/api/v1/employees?search=waqas", headers=admin).json()
    assert [e["full_name"] for e in by_name["items"]] == ["Waqas Haider"]
    by_code = client.get("/api/v1/employees?search=EMP001", headers=admin).json()
    assert by_code["items"][0]["employee_code"] == "EMP001"
    on_leave = client.get("/api/v1/employees?status=on_leave&page_size=50", headers=admin).json()
    assert {e["status"] for e in on_leave["items"]} == {"on_leave"}
    khi = _branch_id(client, admin, "KHI")
    in_khi = client.get(f"/api/v1/employees?branch_id={khi}&page_size=50", headers=admin).json()
    assert {e["branch"]["name"] for e in in_khi["items"]} == {"Karachi Branch"}


def test_manager_sees_only_own_branch_employees(client, manager_lhr, admin):
    page = client.get("/api/v1/employees?page_size=50", headers=manager_lhr).json()
    assert {e["branch"]["name"] for e in page["items"]} == {"Lahore Head Office"}
    khi_employee = client.get(f"/api/v1/employees?branch_id={_branch_id(client, admin, 'KHI')}", headers=admin).json()["items"][0]
    assert client.get(f"/api/v1/employees/{khi_employee['id']}", headers=manager_lhr).status_code == 404


def test_employee_sees_only_self(client, employee):
    page = client.get("/api/v1/employees", headers=employee).json()
    assert page["total"] == 1
    assert page["items"][0]["full_name"] == "Hira Javed"


def test_hr_creates_employee_with_generated_code_and_encrypted_cnic(client, hr, db_session):
    branch_id = _branch_id(client, hr, "KHI")
    body = {
        "full_name": "New Hire",
        "email": "New.Hire@dempo.test",
        "phone": "+92 300 1234567",
        "gender": "female",
        "cnic": "3520212345671",
        "branch_id": branch_id,
        "department_id": _dept_id(client, hr, branch_id, "Sales"),
        "position": "Sales Executive",
        "joining_date": "2026-12-14",
    }
    created = client.post("/api/v1/employees", json=body, headers=hr)
    assert created.status_code == 201, created.text
    data = created.json()
    assert data["employee_code"] == "EMP025"
    assert data["email"] == "new.hire@dempo.test"
    assert data["cnic"] == "35202-1234567-1"
    with db_session() as db:
        stored = db.scalar(select(Employee).where(Employee.employee_code == "EMP025"))
    assert "35202" not in stored.cnic_encrypted

    duplicate = client.post("/api/v1/employees", json=body, headers=hr)
    assert duplicate.status_code == 409


def test_validation_errors(client, hr):
    branch_id = _branch_id(client, hr, "LHR")
    bad_cnic = {"full_name": "X Person", "email": "x.person@dempo.test", "branch_id": branch_id, "cnic": "12345"}
    assert client.post("/api/v1/employees", json=bad_cnic, headers=hr).status_code == 422
    bad_email = {"full_name": "X Person", "email": "not-an-email", "branch_id": branch_id}
    assert client.post("/api/v1/employees", json=bad_email, headers=hr).status_code == 422
    other_dept = _dept_id(client, hr, _branch_id(client, hr, "ISB"), "Sales")
    wrong_dept = {"full_name": "X Person", "email": "x.person@dempo.test", "branch_id": branch_id, "department_id": other_dept}
    assert client.post("/api/v1/employees", json=wrong_dept, headers=hr).status_code == 422


def test_manager_and_employee_cannot_create(client, manager_lhr, employee, admin):
    body = {"full_name": "No Way", "email": "no.way@dempo.test", "branch_id": _branch_id(client, admin, "LHR")}
    assert client.post("/api/v1/employees", json=body, headers=manager_lhr).status_code == 403
    assert client.post("/api/v1/employees", json=body, headers=employee).status_code == 403


def test_cnic_masked_for_manager(client, manager_lhr):
    first = client.get("/api/v1/employees", headers=manager_lhr).json()["items"][0]
    detail = client.get(f"/api/v1/employees/{first['id']}", headers=manager_lhr).json()
    assert "*******" in detail["cnic"]


def test_update_and_deactivate(client, admin):
    target = client.get("/api/v1/employees?search=Ahmed Hassan", headers=admin).json()["items"][0]
    updated = client.patch(f"/api/v1/employees/{target['id']}", json={"position": "Senior Backend Developer"}, headers=admin)
    assert updated.json()["position"] == "Senior Backend Developer"
    deactivated = client.patch(f"/api/v1/employees/{target['id']}", json={"status": "inactive"}, headers=admin)
    assert deactivated.json()["status"] == "inactive"


def test_dashboard_summary_respects_scope(client, admin, manager_lhr, employee):
    all_data = client.get("/api/v1/dashboard/summary", headers=admin).json()
    assert all_data["branches"] == 3 and all_data["total_employees"] == 24
    own = client.get("/api/v1/dashboard/summary", headers=manager_lhr).json()
    assert own["branches"] == 1 and own["total_employees"] < 24
    me = client.get("/api/v1/dashboard/summary", headers=employee).json()
    assert me["total_employees"] == 1


def test_health(client):
    assert client.get("/health").json()["service"] == "backend"
