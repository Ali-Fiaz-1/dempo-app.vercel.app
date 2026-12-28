"""Meetings: who may invite whom, answers, changes and the reminder."""

from datetime import timedelta

from app.services import attendance_service as att
from tests.conftest import auth_headers
from tests.helpers import API, bearer, branch_id, find_employee, find_user

LINK = "https://meet.google.com/abc-defg-hij"


def when(hours=24, minutes=0):
    local = att.to_local(att.utcnow() + timedelta(hours=hours, minutes=minutes))
    return local.strftime("%Y-%m-%dT%H:%M:00")


def create(client, headers, **body):
    base = {"title": "Weekly sync", "kind": "group", "starts_at": when(), "duration_minutes": 30, "link": LINK}
    base.update(body)
    return client.post(f"{API}/meetings", json=base, headers=headers)


def uid(client, headers, email):
    return find_user(client, headers, email)["id"]


def test_group_meeting_invite_answer_and_visibility(client, admin, manager_lhr, employee, hr):
    ids = [uid(client, admin, "employee@dempo.test"), uid(client, admin, "hr@dempo.test")]
    made = create(client, manager_lhr, user_ids=ids[:1] + [uid(client, admin, "manager.karachi@dempo.test")])
    assert made.status_code == 403  # a Branch Manager cannot invite people of another branch
    made = create(client, admin, user_ids=ids)
    assert made.status_code == 201, made.text
    meeting = made.json()
    assert meeting["counts"] == {"accepted": 0, "declined": 0, "pending": 2} and meeting["my_response"] is None and meeting["can_edit"]
    mine = client.get(f"{API}/meetings", headers=employee).json()
    assert [m["id"] for m in mine] == [meeting["id"]] and mine[0]["my_response"] == "pending" and mine[0]["can_edit"] is False
    answered = client.post(f"{API}/meetings/{meeting['id']}/respond", json={"response": "accepted"}, headers=employee)
    assert answered.status_code == 200 and answered.json()["my_response"] == "accepted"
    assert client.get(f"{API}/meetings/{meeting['id']}", headers=admin).json()["counts"]["accepted"] == 1
    assert client.get(f"{API}/meetings/{meeting['id']}", headers=manager_lhr).status_code == 404  # not invited
    assert client.post(f"{API}/meetings/{meeting['id']}/respond", json={"response": "declined"}, headers=admin).status_code == 409  # organizer
    notes = client.get(f"{API}/notifications", headers=employee).json()
    assert any("invited you to a meeting" in n["title"] for n in (notes["items"] if isinstance(notes, dict) else notes))


def test_employees_cannot_create_meetings(client, employee, admin):
    assert create(client, employee, user_ids=[uid(client, admin, "hr@dempo.test")] * 1).status_code == 403
    assert client.get(f"{API}/meetings/people", headers=employee).status_code == 403


def test_one_to_one_needs_exactly_one_person_and_group_at_least_two(client, admin):
    a, b = uid(client, admin, "employee@dempo.test"), uid(client, admin, "hr@dempo.test")
    assert create(client, admin, kind="one_to_one", user_ids=[a, b]).status_code == 422
    assert create(client, admin, kind="one_to_one", user_ids=[a]).status_code == 201
    assert create(client, admin, kind="group", user_ids=[a]).status_code == 422


def test_department_and_team_meetings(client, admin, manager_lhr, employee):
    emp = find_employee(client, admin, "employee@dempo.test")
    dept = emp["department"]["id"]
    made = create(client, manager_lhr, kind="department", department_id=dept, user_ids=[])
    assert made.status_code == 201, made.text
    names = {i["full_name"] for i in made.json()["invitees"]}
    assert "Hira Javed" in names
    assert any(m["id"] == made.json()["id"] for m in client.get(f"{API}/meetings", headers=employee).json())
    # a team
    lead = client.post(
        f"{API}/users", json={"email": "lead.m@dempo.test", "full_name": "Lead M", "role_key": "team_lead", "branch_id": branch_id(client, admin, "LHR")}, headers=admin
    ).json()
    from tests.helpers import activate

    session = activate(client, "lead.m@dempo.test", lead["temporary_password"], "Lead@Pass99").json()
    lead_headers = bearer(session["access_token"])
    team = client.post(
        f"{API}/teams", json={"name": "Core", "branch_id": branch_id(client, admin, "LHR"), "lead_user_id": lead["id"], "member_ids": [emp["id"]]}, headers=admin
    ).json()
    t = create(client, lead_headers, kind="team", team_id=team["id"])
    assert t.status_code == 201, t.text
    assert {i["full_name"] for i in t.json()["invitees"]} == {"Hira Javed"}
    assert create(client, lead_headers, kind="department", department_id=dept).status_code == 403  # leads cannot call a department
    other = find_employee(client, admin, "ahmed.hassan@dempo.test")
    assert create(client, lead_headers, kind="one_to_one", user_ids=[other["user_id"]] if other.get("user_id") else [uid(client, admin, "hr@dempo.test")]).status_code == 403


def test_changing_the_time_resets_answers_and_cancelling_is_final_for_answers(client, admin, employee):
    a = uid(client, admin, "employee@dempo.test")
    m = create(client, admin, kind="one_to_one", user_ids=[a]).json()
    client.post(f"{API}/meetings/{m['id']}/respond", json={"response": "accepted"}, headers=employee)
    moved = client.patch(f"{API}/meetings/{m['id']}", json={"starts_at": when(48)}, headers=admin)
    assert moved.status_code == 200 and moved.json()["counts"]["pending"] == 1
    assert client.patch(f"{API}/meetings/{m['id']}", json={"title": "Hack"}, headers=employee).status_code == 403
    cancelled = client.patch(f"{API}/meetings/{m['id']}", json={"cancelled": True}, headers=admin)
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(f"{API}/meetings/{m['id']}/respond", json={"response": "accepted"}, headers=employee).status_code == 409


def test_bad_input_and_the_reminder(client, admin, employee):
    a = uid(client, admin, "employee@dempo.test")
    assert create(client, admin, kind="one_to_one", user_ids=[a], link="not a link").status_code == 422
    assert create(client, admin, kind="one_to_one", user_ids=[a], starts_at=when(-5)).status_code == 422
    soon = create(client, admin, kind="one_to_one", user_ids=[a], starts_at=when(0, 10))
    assert soon.status_code == 201, soon.text
    got = client.get(f"{API}/notifications", headers=employee).json()
    items = got["items"] if isinstance(got, dict) else got
    assert any(n["title"] == "A meeting starts soon" for n in items)
    again = client.get(f"{API}/notifications", headers=employee).json()
    assert sum(n["title"] == "A meeting starts soon" for n in (again["items"] if isinstance(again, dict) else again)) == 1


def test_people_list_follows_the_role(client, admin, manager_lhr):
    everyone = client.get(f"{API}/meetings/people", headers=admin).json()
    branch_only = client.get(f"{API}/meetings/people", headers=manager_lhr).json()
    assert len(branch_only) < len(everyone) and all(p["branch_name"] == "Lahore Head Office" for p in branch_only)
    assert auth_headers(client, "admin@dempo.test")
