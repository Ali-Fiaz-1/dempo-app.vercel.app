"""Test setup: an in-memory SQLite database loaded with the demo seed data."""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ.setdefault("SEED_PASSWORD", "Dempo@12345")
# Tests never use real keys from a .env file: no outside calls, same results on every computer.
os.environ["GEMINI_API_KEY"] = ""
os.environ["NOTIFICATION_SYNC_SECONDS"] = "0"  # tests expect reminders at once
os.environ["ANTHROPIC_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import SEED_PASSWORD, seed  # noqa: E402
from app.services import email as mail  # noqa: E402

PASSWORD = SEED_PASSWORD


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with TestingSession() as session:
        seed(session)
    yield TestingSession
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_outbox():
    mail.outbox.clear()
    yield


@pytest.fixture()
def client(db_session):
    def override_get_db():
        db = db_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client: TestClient, email: str, password: str = PASSWORD, remember_me: bool = False):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password, "remember_me": remember_me})


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    response = login(client, email)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def admin(client):
    return auth_headers(client, "admin@dempo.test")


@pytest.fixture()
def hr(client):
    return auth_headers(client, "hr@dempo.test")


@pytest.fixture()
def manager_lhr(client):
    return auth_headers(client, "manager.lahore@dempo.test")


@pytest.fixture()
def employee(client):
    return auth_headers(client, "employee@dempo.test")


@pytest.fixture()
def manager_khi(client):
    return auth_headers(client, "manager.karachi@dempo.test")


@pytest.fixture()
def clock(monkeypatch):
    """A fake "now" for attendance: clock.set("2026-12-16 09:05") in Pakistan time."""
    from datetime import datetime

    from app.services import attendance_service as att

    class Clock:
        def set(self, local_text: str):
            local = datetime.fromisoformat(local_text)
            utc = att.to_utc(local)
            monkeypatch.setattr(att, "utcnow", lambda: utc)
            monkeypatch.setattr(att, "today_local", lambda: local.date())
            return self

    return Clock()
