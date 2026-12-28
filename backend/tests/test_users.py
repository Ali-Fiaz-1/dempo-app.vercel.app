"""AUTH-01, AUTH-05, AUTH-06, AUTH-08, AUTH-11: accounts, password links, profile, deactivation, monitoring notice."""

from datetime import timedelta

from sqlalchemy import select

from app.core.timeutil import utcnow
from app.models import PasswordToken
from app.services import email as mail
from app.services import mfa_service
from tests.conftest import PASSWORD, login
from tests.helpers import API, activate, bearer, branch_id, find_employee, find_user, last_token

NEW_PASSWORD = "Fresh@Pass99"


def create(client, headers, **overrides):
    body = {"email": "new.manager@dempo.test", "full_name": "New Manager", "role_key": "branch_manager"}
    body.update(overrides)
    return client.post(f"{API}/users", json=body, headers=headers)


# ------------------------------------------------------------------ AUTH-01 create accounts


def test_admin_creates_account_and_activation_email_is_sent(client, admin):
    response = create(client, admin, email="New.Manager@dempo.test", branch_id=branch_id(client, admin, "KHI"))
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["email"] == "new.manager@dempo.test"
    assert data["role"]["key"] == "branch_manager"
    assert data["has_password"] is False
    assert data["email_sent"] is False  # no SMTP server in tests; the email is only logged
    assert len(mail.outbox) == 1
    assert mail.outbox[0]["to"] == "new.manager@dempo.test"
    assert "/#/activate?token=" in mail.outbox[0]["body"]
    assert data["activation_pending"] is True and data["temporary_password"]  # made by the server, shown once
    assert data["temporary_password"] not in mail.outbox[0]["body"]  # handed over by the administrator, not by e-mail


def test_duplicate_email_is_rejected(client, admin):
    branch = branch_id(client, admin, "KHI")
    assert create(client, admin, branch_id=branch).status_code == 201
    assert create(client, admin, branch_id=branch).status_code == 409
    assert create(client, admin, email="admin@dempo.test", branch_id=branch).status_code == 409


def test_hr_creates_only_employee_accounts(client, hr):
    branch = branch_id(client, hr, "LHR")
    assert create(client, hr, role_key="employee", branch_id=branch).status_code == 201
    assert create(client, hr, email="other@dempo.test", role_key="branch_manager", branch_id=branch).status_code == 403
    assert create(client, hr, email="boss@dempo.test", role_key="super_admin").status_code == 403


def test_manager_and_employee_cannot_create_accounts(client, manager_lhr, employee):
    assert create(client, manager_lhr, role_key="employee", branch_id=branch_id(client, manager_lhr, "LHR")).status_code == 403
    assert create(client, employee, role_key="employee").status_code == 403


def test_branch_and_role_rules(client, admin):
    assert create(client, admin).status_code == 422  # branch required for a manager
    assert create(client, admin, role_key="nonexistent", branch_id=branch_id(client, admin, "KHI")).status_code == 422
    assert create(client, admin, email="root2@dempo.test", role_key="super_admin").status_code == 201  # no branch needed


def test_employee_account_links_existing_employee_or_creates_one(client, admin):
    branch = branch_id(client, admin, "LHR")
    ahmed = find_employee(client, admin, "ahmed.hassan@dempo.test")
    linked = create(client, admin, email="ahmed.hassan@dempo.test", full_name="Ahmed Hassan", role_key="employee", branch_id=branch).json()
    assert linked["employee_code"] == ahmed["employee_code"]

    total_before = client.get(f"{API}/employees", headers=admin).json()["total"]
    created = create(client, admin, email="brand.new@dempo.test", role_key="employee", branch_id=branch).json()
    assert created["employee_code"]
    assert client.get(f"{API}/employees", headers=admin).json()["total"] == total_before + 1


def test_list_users_with_filters(client, admin, hr, manager_lhr):
    everyone = client.get(f"{API}/users?page_size=100", headers=admin).json()
    assert everyone["total"] == 6
    managers = client.get(f"{API}/users?role_key=branch_manager", headers=admin).json()
    assert managers["total"] == 3
    assert client.get(f"{API}/users?search=sana", headers=hr).json()["total"] == 1
    assert client.get(f"{API}/users", headers=manager_lhr).status_code == 403


# ------------------------------------------------------------------ set / reset password (AUTH-01, AUTH-05, AUTH-09)


def _make(client, admin, **overrides):
    created = create(client, admin, branch_id=branch_id(client, admin, "KHI"), **overrides).json()
    return created, created["temporary_password"]


def test_new_account_is_activated_with_the_link_and_then_needs_a_code_at_every_sign_in(client, admin):
    created, temp = _make(client, admin)
    email = "new.manager@dempo.test"
    blocked = login(client, email, temp)
    assert blocked.status_code == 403 and "not activated" in blocked.text  # the temporary password alone never signs in
    done = activate(client, email, temp, NEW_PASSWORD)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["access_token"] and len(body["recovery_codes"]) == 8 and body["user"]["mfa_enabled"] is True
    assert login(client, email, temp).status_code == 401  # the temporary password is gone
    challenge = login(client, email, NEW_PASSWORD)
    assert challenge.status_code == 200 and "mfa_token" in challenge.json() and "access_token" not in challenge.json()


def test_activation_needs_the_right_email_and_temporary_password(client, admin):
    created, temp = _make(client, admin)
    token = last_token()
    base = {"token": token, "email": "new.manager@dempo.test", "temporary_password": temp}
    assert client.post(f"{API}/auth/activate/start", json={**base, "email": "someone.else@dempo.test"}).status_code == 400
    assert client.post(f"{API}/auth/activate/start", json={**base, "temporary_password": "Wrong@Pass1"}).status_code == 400
    assert client.post(f"{API}/auth/activate/start", json={**base, "token": "not-a-real-token-at-all"}).status_code == 400
    assert client.post(f"{API}/auth/activate/start", json=base).status_code == 200


def test_link_works_once_and_a_weak_password_or_wrong_code_does_not_use_it_up(client, admin):
    created, temp = _make(client, admin)
    email, token = "new.manager@dempo.test", last_token()
    started = client.post(f"{API}/auth/activate/start", json={"token": token, "email": email, "temporary_password": temp}).json()
    base = {"token": token, "email": email, "temporary_password": temp, "code": mfa_service.code_at(started["secret"], mfa_service.current_step())}
    assert client.post(f"{API}/auth/activate/complete", json={**base, "new_password": "weak"}).status_code == 422
    assert client.post(f"{API}/auth/activate/complete", json={**base, "new_password": temp}).status_code == 422
    assert client.post(f"{API}/auth/activate/complete", json={**base, "new_password": NEW_PASSWORD, "code": "000000"}).status_code == 422
    assert client.post(f"{API}/auth/activate/complete", json={**base, "new_password": NEW_PASSWORD}).status_code == 200
    assert client.post(f"{API}/auth/activate/start", json={"token": token, "email": email, "temporary_password": temp}).status_code == 400


def test_the_activation_link_cannot_be_used_as_a_password_reset(client, admin):
    _made, _temp = _make(client, admin)
    stolen = client.post(f"{API}/auth/reset-password", json={"token": last_token(), "new_password": NEW_PASSWORD})
    assert stolen.status_code == 400  # it would skip the authenticator step


def test_expired_link_is_rejected(client, admin, db_session):
    created, temp = _make(client, admin)
    token = last_token()
    with db_session() as db:
        for row in db.scalars(select(PasswordToken)):
            row.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    body = {"token": token, "email": "new.manager@dempo.test", "temporary_password": temp}
    assert client.post(f"{API}/auth/activate/start", json=body).status_code == 400
    assert login(client, "new.manager@dempo.test", temp).status_code == 403  # still waiting; the administrator resends


def test_resend_gives_a_new_link_and_the_old_one_stops_working(client, admin):
    created, temp = _make(client, admin)
    first = last_token()
    resent = client.post(f"{API}/users/{created['id']}/resend-setup", headers=admin)
    assert resent.status_code == 200 and resent.json()["temporary_password"] is None  # the same password stays
    second = last_token()
    assert first != second
    body = {"email": "new.manager@dempo.test", "temporary_password": temp}
    assert client.post(f"{API}/auth/activate/start", json={**body, "token": first}).status_code == 400
    assert client.post(f"{API}/auth/activate/start", json={**body, "token": second}).status_code == 200


def test_administrator_can_choose_the_temporary_password_or_make_a_new_one(client, admin):
    created = create(client, admin, branch_id=branch_id(client, admin, "KHI"), initial_password="Given@Pass77").json()
    assert created["temporary_password"] is None
    again = client.post(f"{API}/users/{created['id']}/resend-setup?new_temporary_password=true", headers=admin).json()
    assert again["temporary_password"] and again["temporary_password"] != "Given@Pass77"
    assert activate(client, "new.manager@dempo.test", again["temporary_password"], NEW_PASSWORD).status_code == 200
    weak = create(client, admin, email="x.weak@dempo.test", branch_id=branch_id(client, admin, "KHI"), initial_password="weak")
    assert weak.status_code == 422


def test_forgot_password_does_not_reveal_which_emails_exist(client):
    unknown = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@dempo.test"})
    known = client.post(f"{API}/auth/forgot-password", json={"email": "hr@dempo.test"})
    assert unknown.status_code == known.status_code == 200
    assert unknown.json() == known.json()
    assert len(mail.outbox) == 1 and mail.outbox[0]["to"] == "hr@dempo.test"
    assert "/#/reset-password?token=" in mail.outbox[0]["body"]


def test_reset_password_signs_the_user_out_everywhere(client):
    signed_in = login(client, "hr@dempo.test").json()
    client.post(f"{API}/auth/forgot-password", json={"email": "hr@dempo.test"})
    assert client.post(f"{API}/auth/reset-password", json={"token": last_token(), "new_password": NEW_PASSWORD}).status_code == 200
    assert client.get(f"{API}/auth/me", headers=bearer(signed_in["access_token"])).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": signed_in["refresh_token"]}).status_code == 401
    assert login(client, "hr@dempo.test", PASSWORD).status_code == 401
    assert login(client, "hr@dempo.test", NEW_PASSWORD).status_code == 200


def test_reset_unlocks_a_locked_account(client):
    for _ in range(5):
        login(client, "hr@dempo.test", "Wrong@12345")
    assert login(client, "hr@dempo.test").status_code == 423
    client.post(f"{API}/auth/forgot-password", json={"email": "hr@dempo.test"})
    client.post(f"{API}/auth/reset-password", json={"token": last_token(), "new_password": NEW_PASSWORD})
    assert login(client, "hr@dempo.test", NEW_PASSWORD).status_code == 200


# ------------------------------------------------------------------ AUTH-08 deactivate / reactivate


def test_hr_deactivates_and_reactivates_an_employee_account(client, hr):
    target = find_user(client, hr, "employee@dempo.test")
    session = login(client, "employee@dempo.test").json()

    off = client.post(f"{API}/users/{target['id']}/deactivate", headers=hr)
    assert off.status_code == 200 and off.json()["is_active"] is False
    assert login(client, "employee@dempo.test").status_code == 403
    assert client.get(f"{API}/auth/me", headers=bearer(session["access_token"])).status_code == 401  # old session ends

    on = client.post(f"{API}/users/{target['id']}/activate", headers=hr)
    assert on.status_code == 200 and on.json()["is_active"] is True
    assert login(client, "employee@dempo.test").status_code == 200  # history and account are kept


def test_deactivation_rules(client, admin, hr, employee):
    admin_user = find_user(client, admin, "admin@dempo.test")
    assert client.post(f"{API}/users/{admin_user['id']}/deactivate", headers=hr).status_code == 403  # HR: employees only
    assert client.post(f"{API}/users/{admin_user['id']}/deactivate", headers=admin).status_code == 409  # not yourself
    assert client.post(f"{API}/users/{admin_user['id']}/deactivate", headers=employee).status_code == 403


# ------------------------------------------------------------------ edit accounts, roles


def test_changing_a_role_ends_that_users_sessions(client, admin):
    target = find_user(client, admin, "employee@dempo.test")
    session = login(client, "employee@dempo.test").json()
    changed = client.patch(f"{API}/users/{target['id']}", json={"role_key": "hr_manager"}, headers=admin)
    assert changed.status_code == 200 and changed.json()["role"]["key"] == "hr_manager"
    assert client.get(f"{API}/auth/me", headers=bearer(session["access_token"])).status_code == 401
    assert login(client, "employee@dempo.test").json()["user"]["role"]["key"] == "hr_manager"


def test_role_change_permissions_and_self_protection(client, admin, hr):
    target = find_user(client, hr, "employee@dempo.test")
    assert client.patch(f"{API}/users/{target['id']}", json={"role_key": "hr_manager"}, headers=hr).status_code == 403
    own = find_user(client, admin, "admin@dempo.test")
    assert client.patch(f"{API}/users/{own['id']}", json={"role_key": "employee"}, headers=admin).status_code == 409


def test_hr_edits_employee_accounts_and_the_employee_record_follows(client, hr):
    target = find_user(client, hr, "employee@dempo.test")
    done = client.patch(f"{API}/users/{target['id']}", json={"full_name": "Hira J. Javed", "phone": "+92 300 5550000"}, headers=hr)
    assert done.status_code == 200 and done.json()["full_name"] == "Hira J. Javed"
    assert find_employee(client, hr, "employee@dempo.test")["full_name"] == "Hira J. Javed"
    manager = find_user(client, hr, "manager.lahore@dempo.test")
    assert client.patch(f"{API}/users/{manager['id']}", json={"full_name": "Changed"}, headers=hr).status_code == 403


# ------------------------------------------------------------------ AUTH-06 profile and password


def test_user_edits_own_profile(client, employee):
    done = client.patch(f"{API}/auth/me", json={"full_name": "Hira Javed Khan", "phone": "+92 300 7770000"}, headers=employee)
    assert done.status_code == 200
    assert done.json()["full_name"] == "Hira Javed Khan" and done.json()["phone"] == "+92 300 7770000"
    assert client.get(f"{API}/auth/me", headers=employee).json()["full_name"] == "Hira Javed Khan"
    assert client.patch(f"{API}/auth/me", json={"phone": "abc"}, headers=employee).status_code == 422


def test_change_password_needs_the_current_one(client, employee):
    path = f"{API}/auth/change-password"
    assert client.post(path, json={"current_password": "Wrong@12345", "new_password": NEW_PASSWORD}, headers=employee).status_code == 400
    assert client.post(path, json={"current_password": PASSWORD, "new_password": "weak"}, headers=employee).status_code == 422
    done = client.post(path, json={"current_password": PASSWORD, "new_password": NEW_PASSWORD}, headers=employee)
    assert done.status_code == 200
    new_session = done.json()
    assert client.get(f"{API}/auth/me", headers=bearer(new_session["access_token"])).status_code == 200  # this device stays in
    assert client.get(f"{API}/auth/me", headers=employee).status_code == 401  # the old token is gone
    assert login(client, "employee@dempo.test", PASSWORD).status_code == 401
    assert login(client, "employee@dempo.test", NEW_PASSWORD).status_code == 200


# ------------------------------------------------------------------ AUTH-11 monitoring notice


def test_monitoring_notice_is_accepted_once(client, employee):
    notice = client.get(f"{API}/auth/monitoring-notice", headers=employee).json()
    assert notice["text"] and notice["accepted_at"] is None
    assert client.get(f"{API}/auth/me", headers=employee).json()["monitoring_accepted_at"] is None

    first = client.post(f"{API}/auth/accept-monitoring-notice", headers=employee).json()
    assert first["accepted_at"]
    second = client.post(f"{API}/auth/accept-monitoring-notice", headers=employee).json()
    assert second["accepted_at"] == first["accepted_at"]  # the first acceptance time is kept
    assert client.get(f"{API}/auth/me", headers=employee).json()["monitoring_accepted_at"] == first["accepted_at"]
