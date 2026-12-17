"""Two-step sign-in (TOTP): setup, sign-in with a code, replay, recovery codes, lock-out, admin reset."""

from sqlalchemy import select

from app.models import User
from app.services import mfa_service
from tests.conftest import PASSWORD, login


def auth(body):
    return {"Authorization": f"Bearer {body['access_token']}"}


def _enable(client, email="admin@dempo.test"):
    headers = auth(login(client, email).json())
    secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
    step = mfa_service.current_step()
    code = mfa_service.code_at(secret, step)
    r = client.post("/api/v1/auth/mfa/enable", headers=headers, json={"code": code})
    assert r.status_code == 200, r.text
    return secret, step, r.json()["recovery_codes"], headers


def test_code_matches_the_rfc_6238_test_vector():
    # RFC 6238 appendix B, SHA-1, secret "12345678901234567890", time 59 s -> 94287082 (8 digits); our 6 digits are its last 6
    import base64

    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert mfa_service.code_at(secret, 59 // 30) == "287082"


def test_setup_is_not_active_until_a_code_is_confirmed(client):
    headers = auth(login(client, "admin@dempo.test").json())
    setup = client.post("/api/v1/auth/mfa/setup", headers=headers).json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/")
    assert client.post("/api/v1/auth/mfa/enable", headers=headers, json={"code": "000000"}).status_code == 422
    assert login(client, "admin@dempo.test").json().get("access_token")  # still signs in with the password alone


def test_login_needs_the_code_once_enabled(client):
    secret, step, recovery, _ = _enable(client)
    assert len(recovery) == 8
    first = login(client, "admin@dempo.test").json()
    assert first["mfa_required"] is True and "access_token" not in first
    wrong = client.post("/api/v1/auth/mfa/login", json={"mfa_token": first["mfa_token"], "code": "123456"})
    assert wrong.status_code == 401
    # the step used while enabling cannot be used again (replay); the next step is accepted
    replay = client.post("/api/v1/auth/mfa/login", json={"mfa_token": first["mfa_token"], "code": mfa_service.code_at(secret, step)})
    assert replay.status_code == 401
    ok = client.post("/api/v1/auth/mfa/login", json={"mfa_token": first["mfa_token"], "code": mfa_service.code_at(secret, step + 1)})
    assert ok.status_code == 200 and ok.json()["user"]["mfa_enabled"] is True
    assert client.get("/api/v1/auth/me", headers=auth(ok.json())).status_code == 200


def test_recovery_code_works_once(client):
    _, _, recovery, _ = _enable(client)
    token = login(client, "admin@dempo.test").json()["mfa_token"]
    assert client.post("/api/v1/auth/mfa/login", json={"mfa_token": token, "code": recovery[0]}).status_code == 200
    token = login(client, "admin@dempo.test").json()["mfa_token"]
    assert client.post("/api/v1/auth/mfa/login", json={"mfa_token": token, "code": recovery[0]}).status_code == 401


def test_a_normal_access_token_is_not_an_mfa_token(client):
    _enable(client)
    access = login(client, "hr@dempo.test").json()["access_token"]
    assert client.post("/api/v1/auth/mfa/login", json={"mfa_token": access, "code": "123456"}).status_code == 401


def test_wrong_codes_lock_the_account(client):
    _enable(client)
    for _ in range(5):
        token = login(client, "admin@dempo.test").json().get("mfa_token")
        if token is None:
            break
        client.post("/api/v1/auth/mfa/login", json={"mfa_token": token, "code": "111111"})
    assert login(client, "admin@dempo.test").status_code == 423


def test_disable_needs_password_and_code_and_admin_can_reset(client, db_session):
    secret, step, _, headers = _enable(client, "hr@dempo.test")
    bad = client.post("/api/v1/auth/mfa/disable", headers=headers, json={"password": "Wrong@12345", "code": mfa_service.code_at(secret, step + 1)})
    assert bad.status_code == 403
    # the admin resets HR's two-step (lost phone)
    admin = auth(login(client, "admin@dempo.test").json())
    with db_session() as db:
        hr_id = str(db.scalar(select(User).where(User.email == "hr@dempo.test")).id)
    assert client.post(f"/api/v1/users/{hr_id}/mfa/reset", headers=admin).json()["mfa_enabled"] is False
    assert login(client, "hr@dempo.test").json().get("access_token")
    # an employee cannot reset anyone
    emp = auth(login(client, "employee@dempo.test").json())
    assert client.post(f"/api/v1/users/{hr_id}/mfa/reset", headers=emp).status_code == 403
    assert PASSWORD
