"""Calendar, recognition and the weekly summary e-mail."""

from datetime import timedelta

from app.services import attendance_service as att
from app.services import company_settings as company
from app.services import email, jobs
from tests.helpers import API


def month() -> str:
    return att.today_local().strftime("%Y-%m")


def test_calendar_shows_my_shifts_and_holidays(client, admin, employee):
    tomorrow = att.today_local() + timedelta(days=1)
    target = tomorrow.strftime("%Y-%m")
    holiday = client.post(f"{API}/holidays", headers=admin, json={"name": "Test day off", "holiday_date": tomorrow.isoformat()})
    assert holiday.status_code == 201, holiday.text
    mine = client.get(f"{API}/calendar", headers=employee, params={"month": target}).json()
    assert any(e["kind"] == "holiday" and e["title"] == "Test day off" for e in mine)
    assert not any(e["kind"] == "shift" and e["day"] == tomorrow.isoformat() for e in mine)
    assert any(e["kind"] == "shift" for e in client.get(f"{API}/calendar", headers=employee, params={"month": _next(target)}).json())


def _next(value: str) -> str:
    year, number = int(value[:4]), int(value[5:])
    return f"{year + number // 12}-{number % 12 + 1:02d}"


def test_calendar_needs_a_real_month_and_a_sign_in(client, employee):
    assert client.get(f"{API}/calendar", headers=employee, params={"month": "2026-13"}).status_code == 422
    assert client.get(f"{API}/calendar", params={"month": month()}).status_code == 401


def test_a_manager_recognises_and_the_employee_sees_it(client, manager_lhr, employee):
    people = client.get(f"{API}/recognitions/people", headers=manager_lhr).json()
    assert people
    me = client.get(f"{API}/auth/me", headers=employee).json()
    person = next(p for p in people if p["full_name"] == me["full_name"])
    given = client.post(f"{API}/recognitions", headers=manager_lhr, json={"employee_id": person["id"], "badge": "helpful", "message": "Helped a new colleague"})
    assert given.status_code == 201, given.text
    mine = client.get(f"{API}/recognitions", headers=employee, params={"mine": True}).json()
    assert mine[0]["message"] == "Helped a new colleague" and mine[0]["mine"] and not mine[0]["can_delete"]
    bell = client.get(f"{API}/notifications", headers=employee).json()["items"]
    assert any(n["title"].endswith("recognised your work: Helpful") for n in bell)
    assert client.delete(f"{API}/recognitions/{given.json()['id']}", headers=employee).status_code == 404
    assert client.delete(f"{API}/recognitions/{given.json()['id']}", headers=manager_lhr).status_code == 204


def test_an_employee_cannot_give_recognition(client, employee):
    assert client.get(f"{API}/recognitions/people", headers=employee).status_code == 403


def test_weekly_summary_is_off_until_turned_on_and_sends_each_week_once(client, db_session, admin, manager_lhr, employee, monkeypatch):
    sent = []
    monkeypatch.setattr(email, "send_email", lambda to, subject, body: sent.append((to, subject, body)) or True)
    preview = client.post(f"{API}/reports/weekly/send-me", headers=manager_lhr).json()
    assert preview["sent"] and "weekly summary" in preview["subject"] and "Tasks completed:" in preview["text"]
    assert client.post(f"{API}/reports/weekly/send-me", headers=employee).status_code == 403
    sent.clear()
    db = db_session()
    assert jobs.weekly_report.send_weekly(db)["reason"] == "off"
    assert client.patch(f"{API}/settings", headers=admin, json={"weekly_report_enabled": True}).status_code == 200
    db.expire_all()
    assert jobs.weekly_report.send_weekly(db)["sent"] >= 2
    assert jobs.weekly_report.send_weekly(db)["reason"] == "already sent"
    assert len(sent) == len({to for to, _, _ in sent})
    assert company.get(db).weekly_report_enabled
    db.close()
