"""The first Super Admin on a new, empty system (python -m app.create_admin)."""

import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.create_admin import AdminError, create_admin
from app.main import app
from app.models import AuditLog, Branch, Employee, Role, User

PASSWORD = "Aa1" + secrets.token_hex(8)


@pytest.fixture()
def empty_db():
    """Tables only: no roles, no accounts, like a real server on day one."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        yield db


def test_first_admin_can_sign_in_on_an_empty_system(empty_db):
    create_admin(empty_db, " Owner@Company.com ", "Owner", PASSWORD)
    assert empty_db.scalar(select(func.count()).select_from(Role)) == 4
    assert empty_db.scalar(select(func.count()).select_from(Branch)) == 0  # no demo data
    assert empty_db.scalar(select(func.count()).select_from(Employee)) == 0
    assert empty_db.scalar(select(AuditLog.action)) == "user_created"

    app.dependency_overrides[get_db] = lambda: empty_db
    try:
        client = TestClient(app)
        r = client.post("/api/v1/auth/login", json={"email": "owner@company.com", "password": PASSWORD})
        assert r.status_code == 200, r.text
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        made = client.post("/api/v1/branches", headers=headers, json={"name": "Main", "code": "MAIN", "city": "Lahore"})
        assert made.status_code == 201, made.text  # the new admin can start the setup
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_bad_input_changes_nothing(empty_db):
    for email, name, password in (("nope", "A", PASSWORD), ("a@company.com", " ", PASSWORD), ("a@company.com", "A", "weak")):
        with pytest.raises(AdminError):
            create_admin(empty_db, email, name, password)
    assert empty_db.scalar(select(func.count()).select_from(User)) == 0
    create_admin(empty_db, "a@company.com", "A", PASSWORD)
    with pytest.raises(AdminError, match="already exists"):
        create_admin(empty_db, "A@company.com", "B", PASSWORD)
