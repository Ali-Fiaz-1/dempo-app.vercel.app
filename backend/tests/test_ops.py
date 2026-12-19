"""Part 4.4: Web Push, scheduled jobs, retention."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core import scheduler
from app.core.config import settings
from app.models import AuditLog, Employee, PostureEvent, PushSubscription, Suggestion
from app.services import alerts, jobs, push
from app.services import attendance_service as att
from tests.helpers import API

SUB = {"endpoint": "https://push.example.com/send/abc123", "p256dh": "BPubKeyPubKeyPubKey", "auth": "authsecret1234", "user_agent": "Chrome"}


@pytest.fixture()
def db(db_session):
    with db_session() as session:
        yield session


@pytest.fixture()
def vapid(monkeypatch):
    monkeypatch.setattr(settings, "vapid_public_key", "BPublicKeyForTests")
    monkeypatch.setattr(settings, "vapid_private_key", "private-key-for-tests")


def test_push_is_off_without_keys_and_on_with_them(client, employee, vapid, monkeypatch):
    assert client.get(f"{API}/push/public-key").json() == {"enabled": True, "public_key": "BPublicKeyForTests"}
    monkeypatch.setattr(settings, "vapid_private_key", None)
    assert client.get(f"{API}/push/public-key").json() == {"enabled": False, "public_key": None}


def test_subscribe_replaces_and_unsubscribe_removes(client, employee, manager_lhr, db):
    assert client.post(f"{API}/push/subscribe", json=SUB).status_code == 401
    assert client.post(f"{API}/push/subscribe", json=SUB, headers=employee).status_code == 204
    assert client.post(f"{API}/push/subscribe", json=SUB, headers=employee).status_code == 204  # the same browser twice is one row
    assert len(db.scalars(select(PushSubscription)).all()) == 1
    client.post(f"{API}/push/subscribe", json=SUB, headers=manager_lhr)  # now another person signed in on that browser
    db.expire_all()
    assert db.scalars(select(PushSubscription)).one().user_id != db.scalar(select(Employee).where(Employee.full_name == "Hira Javed")).user_id
    assert client.post(f"{API}/push/unsubscribe", json={"endpoint": SUB["endpoint"]}, headers=employee).status_code == 204
    assert len(db.scalars(select(PushSubscription)).all()) == 1  # not theirs any more, so not removed by them
    assert client.post(f"{API}/push/unsubscribe", json={"endpoint": SUB["endpoint"]}, headers=manager_lhr).status_code == 204
    assert db.scalars(select(PushSubscription)).all() == []


def test_an_alert_is_pushed_to_each_recipient_and_a_dead_subscription_is_removed(client, employee, manager_lhr, vapid, db, monkeypatch):
    client.post(f"{API}/push/subscribe", json=SUB, headers=employee)
    client.post(f"{API}/push/subscribe", json={**SUB, "endpoint": "https://push.example.com/send/gone"}, headers=employee)
    sent = []

    def fake(sub, payload):
        sent.append((sub.endpoint, payload))
        return 410 if sub.endpoint.endswith("gone") else 201

    monkeypatch.setattr(push, "_send", fake)
    hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
    alerts.raise_alert(db, kind="inactivity", severity="critical", title="Hira is inactive", body="15 minutes", employee=hira,
                       recipients=alerts.employee_user(hira) + alerts.branch_managers(db, hira.branch_id))
    db.commit()
    assert len(sent) == 2 and '"title": "Hira is inactive"' in sent[0][1] and '"severity": "critical"' in sent[0][1]
    assert [s.endpoint for s in db.scalars(select(PushSubscription))] == [SUB["endpoint"]]  # the gone one was deleted


def test_a_broken_push_never_stops_the_alert(client, employee, vapid, db, monkeypatch):
    client.post(f"{API}/push/subscribe", json=SUB, headers=employee)
    monkeypatch.setattr(push, "_send", lambda sub, payload: 0)
    hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
    assert alerts.raise_alert(db, kind="late", severity="low", title="late", employee=hira, recipients=alerts.employee_user(hira)) is not None
    assert len(db.scalars(select(PushSubscription)).all()) == 1


def test_cron_endpoints_need_the_secret(client, admin, employee, monkeypatch):
    assert client.get(f"{API}/system/cron/nightly").status_code == 503
    monkeypatch.setattr(settings, "cron_secret", "s3cret")
    assert client.get(f"{API}/system/cron/nightly").status_code == 401
    assert client.get(f"{API}/system/cron/tick", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get(f"{API}/system/cron/nightly", headers={"Authorization": "Bearer s3cret"})
    assert ok.status_code == 200 and {"day", "absent_marked", "suggestions", "purged"} <= set(ok.json())
    assert client.get(f"{API}/system/cron/tick", headers={"Authorization": "Bearer s3cret"}).json() == {"alerts_raised": 0}
    assert client.post(f"{API}/system/run/tick", headers=employee).status_code == 403
    assert client.post(f"{API}/system/run/nightly", headers=admin).status_code == 200
    assert client.post(f"{API}/system/run/other", headers=admin).status_code == 404


def test_nightly_closes_the_day_runs_the_rules_and_removes_old_data(client, clock, admin, db):
    clock.set("2026-12-16 01:00")
    cam_id = uuid.UUID(client.get(f"{API}/cameras", headers=admin).json()[0]["id"])
    hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
    now = att.utcnow()
    for age in (30, 400):  # a month old stays, 400 days old goes (retention 365)
        db.add(PostureEvent(employee_id=hira.id, camera_id=cam_id, kind="minute", posture="good", activity="working", confidence=0.9, reasons=[],
                            captured_at=now - timedelta(days=age)))
    db.add(AuditLog(action="old_thing", created_at=now - timedelta(days=500)))
    db.add(AuditLog(action="recent_thing", created_at=now - timedelta(days=5)))
    db.commit()
    result = jobs.nightly(db)
    assert result["day"] == "2026-12-15" and result["purged"]["posture_events"] == 1 and result["purged"]["audit_logs"] == 1
    assert result["absent_marked"] > 0  # everyone without an entry on Dec 15 (a Tuesday) is Absent
    assert [e.action for e in db.scalars(select(AuditLog).where(AuditLog.action.like("%_thing")))] == ["recent_thing"]
    assert len(db.scalars(select(PostureEvent)).all()) == 1
    assert jobs.nightly(db)["absent_marked"] == 0  # safe to run twice
    assert isinstance(db.scalars(select(Suggestion)).all(), list)


def test_the_scheduler_does_not_repeat_a_night_that_is_in_the_audit_log(client, clock, db, monkeypatch):
    clock.set("2026-12-16 00:30")
    calls = []
    monkeypatch.setattr(jobs, "nightly", lambda session: calls.append(1) or {"day": "x"})
    monkeypatch.setattr(scheduler, "SessionLocal", lambda: _Ctx(db))
    assert scheduler._already_ran(db, "job_nightly", att.today_local()) is False
    assert scheduler.run_job("nightly") == {"day": "x"} and calls == [1]
    assert scheduler._already_ran(db, "job_nightly", att.today_local()) is True


class _Ctx:
    def __init__(self, session):
        self.session = session

    def __enter__(self):
        return self.session

    def __exit__(self, *exc):
        return False


def test_security_headers_on_every_answer(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"


def test_an_unhandled_error_gets_an_id_and_shows_on_the_status_page(client, admin, employee):
    from app.main import app

    @app.get("/_boom_for_test")
    def boom():
        raise RuntimeError("test failure")

    r = client.get("/_boom_for_test")
    assert r.status_code == 500
    body = r.json()
    assert len(body["error_id"]) == 8 and body["error_id"] in body["detail"]
    assert r.headers["x-content-type-options"] == "nosniff"  # the safety headers are still there
    status = client.get("/api/v1/system/status", headers=admin).json()
    assert status["database"] == "ok" and status["errors"]["since_start"] >= 1
    assert status["errors"]["recent"][0]["id"] == body["error_id"] and status["errors"]["recent"][0]["type"] == "RuntimeError"
    assert status["scheduler"]["tick_late"] is True  # nothing has run in a fresh test database
    assert client.get("/api/v1/system/status", headers=employee).status_code == 403


def test_health_answers_503_when_the_database_is_down(client, monkeypatch):
    import app.main as main

    class Broken:
        def __enter__(self):
            raise RuntimeError("db down")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "SessionLocal", lambda: Broken())
    r = client.get("/health")
    assert r.status_code == 503 and r.json()["status"] == "degraded"


def test_without_a_timer_the_first_bell_poll_after_five_minutes_runs_the_tick(client, admin, db, monkeypatch):
    def ticks():
        return len(db.scalars(select(AuditLog).where(AuditLog.action == "job_tick")).all())

    def age_runs(minutes):
        for row in db.scalars(select(AuditLog).where(AuditLog.action == "job_tick")).all():
            row.created_at = row.created_at - timedelta(minutes=minutes)
        db.commit()

    monkeypatch.delenv("VERCEL", raising=False)
    client.get(f"{API}/notifications/unread-count", headers=admin)
    assert ticks() == 0  # not on Vercel: nothing happens here
    monkeypatch.setenv("VERCEL", "1")
    client.get(f"{API}/notifications/unread-count", headers=admin)
    assert ticks() == 1
    age_runs(3)
    client.get(f"{API}/notifications/unread-count", headers=admin)
    assert ticks() == 1  # not due yet
    age_runs(3)
    client.get(f"{API}/notifications/unread-count", headers=admin)
    assert ticks() == 2
    monkeypatch.setattr(settings, "scheduler_enabled", True)
    age_runs(10)
    client.get(f"{API}/notifications/unread-count", headers=admin)
    assert ticks() == 2  # the built-in scheduler owns the job
