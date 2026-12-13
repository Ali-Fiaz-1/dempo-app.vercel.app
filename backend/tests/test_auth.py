"""AUTH-02, AUTH-03 (FYP decision table + lock-out), AUTH-09 and session handling."""

from sqlalchemy import select

from app.core.security import is_strong_password
from app.models import AuditLog, User
from tests.conftest import PASSWORD, login


def test_valid_login_returns_tokens_and_user(client):
    response = login(client, "admin@dempo.test")
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["expires_in"] == 15 * 60
    assert body["user"]["role"]["key"] == "super_admin"
    assert body["user"]["employee_code"].startswith("EMP")


def test_email_is_case_insensitive(client):
    assert login(client, "ADMIN@dempo.test").status_code == 200


# Decision table case 1: user does not exist
def test_unknown_user_rejected(client):
    response = login(client, "nobody@dempo.test")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


# Decision table case 2: wrong password
def test_wrong_password_rejected(client):
    response = login(client, "admin@dempo.test", "Wrong@12345")
    assert response.status_code == 401


# Decision table case 3: account inactive
def test_inactive_account_rejected(client, db_session):
    with db_session() as db:
        db.scalar(select(User).where(User.email == "employee@dempo.test")).is_active = False
        db.commit()
    response = login(client, "employee@dempo.test")
    assert response.status_code == 403
    assert "deactivated" in response.json()["detail"]


# Decision table case 4: no role assigned
def test_no_role_rejected(client, db_session):
    with db_session() as db:
        db.scalar(select(User).where(User.email == "employee@dempo.test")).role_id = None
        db.commit()
    response = login(client, "employee@dempo.test")
    assert response.status_code == 403
    assert "No role" in response.json()["detail"]


# Decision table case 5 is test_valid_login_returns_tokens_and_user.


def test_lockout_after_five_failures(client):
    for _ in range(5):
        assert login(client, "hr@dempo.test", "Wrong@12345").status_code == 401
    locked = login(client, "hr@dempo.test", PASSWORD)
    assert locked.status_code == 423
    assert "locked" in locked.json()["detail"].lower()


def test_login_attempts_are_audited(client, db_session):
    login(client, "admin@dempo.test", "Wrong@12345")
    login(client, "admin@dempo.test")
    with db_session() as db:
        actions = list(db.scalars(select(AuditLog.action)))
    assert "login_failed" in actions and "login_success" in actions


def test_me_requires_token(client, admin):
    assert client.get("/api/v1/auth/me").status_code == 401
    me = client.get("/api/v1/auth/me", headers=admin)
    assert me.status_code == 200
    assert "branches.manage" in me.json()["role"]["permissions"]


def test_refresh_rotates_and_old_token_is_rejected(client):
    tokens = login(client, "admin@dempo.test", remember_me=True).json()
    first = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert first.status_code == 200
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401


def test_logout_revokes_refresh_token(client):
    tokens = login(client, "admin@dempo.test").json()
    assert client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_invalid_access_token_rejected(client):
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_password_rules():
    assert is_strong_password("Dempo@12345")
    assert not is_strong_password("short1A")
    assert not is_strong_password("alllowercase1")
    assert not is_strong_password("ALLUPPERCASE1")
    assert not is_strong_password("NoDigitsHere")


def test_passwords_are_hashed(db_session):
    with db_session() as db:
        user = db.scalar(select(User).where(User.email == "admin@dempo.test"))
    assert user.password_hash.startswith("$argon2")
    assert PASSWORD not in user.password_hash
