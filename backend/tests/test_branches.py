"""BRCH-01, BRCH-02, departments and the branch limit of AUTH-04."""

NEW_BRANCH = {"name": "Multan Branch", "code": "mux", "city": "Multan", "address": "Bosan Road, Multan"}


def _branches(client, headers):
    return {b["code"]: b for b in client.get("/api/v1/branches", headers=headers).json()}


def test_admin_sees_all_branches_with_counts(client, admin):
    branches = _branches(client, admin)
    assert set(branches) == {"LHR", "KHI", "ISB"}
    assert branches["LHR"]["employee_count"] > 0
    assert branches["LHR"]["department_count"] == 4
    assert branches["KHI"]["manager"]["email"] == "manager.karachi@dempo.test"


def test_manager_sees_only_own_branch(client, manager_lhr, admin):
    assert set(_branches(client, manager_lhr)) == {"LHR"}
    khi_id = _branches(client, admin)["KHI"]["id"]
    assert client.get(f"/api/v1/branches/{khi_id}", headers=manager_lhr).status_code == 403


def test_create_edit_branch(client, admin):
    created = client.post("/api/v1/branches", json=NEW_BRANCH, headers=admin)
    assert created.status_code == 201
    assert created.json()["code"] == "MUX"
    assert created.json()["working_days"] == [0, 1, 2, 3, 4, 5]  # Sunday off by default
    duplicate = client.post("/api/v1/branches", json=NEW_BRANCH, headers=admin)
    assert duplicate.status_code == 409
    edited = client.patch(f"/api/v1/branches/{created.json()['id']}", json={"city": "Multan Cantt"}, headers=admin)
    assert edited.json()["city"] == "Multan Cantt"


def test_only_admin_manages_branches(client, manager_lhr, hr, employee):
    for headers in (manager_lhr, hr, employee):
        assert client.post("/api/v1/branches", json=NEW_BRANCH, headers=headers).status_code == 403


def test_employee_cannot_list_branches(client, employee):
    assert client.get("/api/v1/branches", headers=employee).status_code == 403


def test_branch_with_employees_cannot_be_deleted(client, admin):
    lhr = _branches(client, admin)["LHR"]
    assert client.delete(f"/api/v1/branches/{lhr['id']}", headers=admin).status_code == 409
    new = client.post("/api/v1/branches", json=NEW_BRANCH, headers=admin).json()
    assert client.delete(f"/api/v1/branches/{new['id']}", headers=admin).status_code == 204


def test_deactivated_branch_rejects_new_employees(client, admin, hr):
    isb = _branches(client, admin)["ISB"]
    assert client.post(f"/api/v1/branches/{isb['id']}/deactivate", headers=admin).json()["status"] == "inactive"
    response = client.post(
        "/api/v1/employees", json={"full_name": "Test Person", "email": "test.person@dempo.test", "branch_id": isb["id"]}, headers=hr
    )
    assert response.status_code == 400
    assert client.post(f"/api/v1/branches/{isb['id']}/activate", headers=admin).json()["status"] == "active"


def test_departments_per_branch(client, admin, manager_lhr):
    branches = _branches(client, admin)
    khi = branches["KHI"]["id"]
    created = client.post("/api/v1/departments", json={"branch_id": khi, "name": "Finance"}, headers=admin)
    assert created.status_code == 201
    assert client.post("/api/v1/departments", json={"branch_id": khi, "name": "Finance"}, headers=admin).status_code == 409
    names = [d["name"] for d in client.get(f"/api/v1/departments?branch_id={khi}", headers=admin).json()]
    assert "Finance" in names
    # A branch manager has no edit rights and only sees their own branch's departments.
    assert client.post("/api/v1/departments", json={"branch_id": khi, "name": "Legal"}, headers=manager_lhr).status_code == 403
    visible = {d["branch_id"] for d in client.get("/api/v1/departments", headers=manager_lhr).json()}
    assert visible == {branches["LHR"]["id"]}
