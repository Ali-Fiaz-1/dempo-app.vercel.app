"""Download everything about a person, and erase a person who left."""

import json

from sqlalchemy import select

from app.models import Alert, AuditLog, Document, Employee, Notification, User
from tests.helpers import API, find_employee, find_user


def _hira(client, hr):
    return find_employee(client, hr, "employee@dempo.test")


def test_download_has_the_person_and_no_secrets(client, hr, employee):
    hira = _hira(client, hr)
    r = client.get(f"{API}/employees/{hira['id']}/data-export", headers=hr)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = json.loads(r.content)
    assert data["employee"]["full_name"] == "Hira Javed" and data["employee"]["cnic"]
    assert "password_hash" not in r.text and "encoding_encrypted" not in r.text and "totp_secret" not in r.text
    assert isinstance(data["attendance"], list) and "posture_events" in data and data["account"]["email"] == "employee@dempo.test"
    # an employee downloads their own, and cannot download somebody else's
    mine = client.get(f"{API}/auth/me/data", headers=employee)
    assert mine.status_code == 200 and json.loads(mine.content)["employee"]["full_name"] == "Hira Javed"
    assert client.get(f"{API}/employees/{hira['id']}/data-export", headers=employee).status_code == 403


def test_erase_needs_deactivation_confirmation_and_removes_personal_data(client, hr, db_session):
    hira = _hira(client, hr)
    # still active: refused
    assert client.post(f"{API}/employees/{hira['id']}/erase", json={"confirm_code": hira["employee_code"]}, headers=hr).status_code == 409
    client.patch(f"{API}/employees/{hira['id']}", json={"status": "inactive"}, headers=hr)
    assert client.post(f"{API}/employees/{hira['id']}/erase", json={"confirm_code": "WRONG"}, headers=hr).status_code == 422
    done = client.post(f"{API}/employees/{hira['id']}/erase", json={"confirm_code": hira["employee_code"]}, headers=hr)
    assert done.status_code == 200, done.text
    assert done.json()["full_name"].startswith("Former employee")
    with db_session() as db:
        e = db.scalar(select(Employee).where(Employee.employee_code == hira["employee_code"]))
        assert e.phone is None and e.cnic_encrypted is None and e.address is None and e.photo_url is None and e.email.endswith("@erased.invalid")
        u = db.get(User, e.user_id)
        assert u.is_active is False and u.password_hash is None and u.email.endswith("@erased.invalid")
        assert db.scalar(select(Notification).where(Notification.user_id == u.id)) is None
        assert db.scalar(select(Document).where(Document.employee_id == e.id)) is None
        assert db.scalar(select(Alert).where(Alert.employee_id == e.id)) is None
        assert db.scalar(select(AuditLog).where(AuditLog.action == "employee_erased")) is not None
    # the erased person can no longer sign in
    from tests.conftest import login

    assert login(client, "employee@dempo.test").status_code == 401
    assert find_user  # helper imported for symmetry with other tests


def test_a_manager_cannot_erase(client, manager_lhr, hr):
    hira = _hira(client, hr)
    assert client.post(f"{API}/employees/{hira['id']}/erase", json={"confirm_code": hira["employee_code"]}, headers=manager_lhr).status_code == 403
