"""ATND-09: leave requests, approval, yearly quotas and balances."""

from tests.conftest import auth_headers
from tests.helpers import API, find_employee

REQUESTS = f"{API}/leave/requests"


def ask(client, headers, start, end, leave_type="annual", reason="Family event"):
    return client.post(REQUESTS, json={"leave_type": leave_type, "start_date": start, "end_date": end, "reason": reason}, headers=headers)


def balance(client, headers, leave_type="annual", year=2026, employee_id=None):
    path = f"{API}/leave/balance?year={year}" + (f"&employee_id={employee_id}" if employee_id else "")
    return next(b for b in client.get(path, headers=headers).json()["balances"] if b["leave_type"] == leave_type)


# ------------------------------------------------------------------ quotas


def test_default_quotas_and_who_can_change_them(client, employee, hr):
    policy = {p["leave_type"]: p["yearly_days"] for p in client.get(f"{API}/leave/policy", headers=employee).json()}
    assert policy == {"annual": 14, "sick": 8, "casual": 10}
    new = {"policies": [{"leave_type": "annual", "yearly_days": 20}]}
    assert client.put(f"{API}/leave/policy", json=new, headers=employee).status_code == 403
    changed = client.put(f"{API}/leave/policy", json=new, headers=hr)
    assert changed.status_code == 200 and {p["leave_type"]: p["yearly_days"] for p in changed.json()}["annual"] == 20
    assert balance(client, employee)["quota"] == 20
    assert client.put(f"{API}/leave/policy", json={"policies": [{"leave_type": "annual", "yearly_days": -1}]}, headers=hr).status_code == 422


# ------------------------------------------------------------------ request, approve, balance, calendar


def test_request_approve_updates_balance_and_calendar(client, employee, manager_lhr):
    created = ask(client, employee, "2026-12-21", "2026-12-23")  # Monday to Wednesday
    assert created.status_code == 201, created.text
    leave = created.json()
    assert leave["status"] == "pending" and leave["days"] == 3 and leave["employee"]["employee_code"]
    assert balance(client, employee) == {"leave_type": "annual", "quota": 14, "used": 0, "pending": 3, "remaining": 11}

    approved = client.post(f"{REQUESTS}/{leave['id']}/approve", json={"comment": "Enjoy"}, headers=manager_lhr)
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved" and approved.json()["decided_by"]["full_name"] == "Usman Tariq"
    assert approved.json()["decision_comment"] == "Enjoy" and approved.json()["decided_at"].endswith("Z")
    assert balance(client, employee) == {"leave_type": "annual", "quota": 14, "used": 3, "pending": 0, "remaining": 11}

    month = client.get(f"{API}/attendance/calendar?month=2026-12", headers=employee).json()
    by_day = {d["date"]: d for d in month["days"]}
    assert all(by_day[d]["status"] == "leave" and by_day[d]["note"] == "annual" for d in ("2026-12-21", "2026-12-22", "2026-12-23"))
    assert by_day["2026-12-24"]["status"] != "leave"


def test_weekly_offs_and_holidays_are_not_counted(client, employee):
    sunday_in_range = ask(client, employee, "2026-12-19", "2026-12-21").json()  # Saturday, Sunday, Monday
    assert sunday_in_range["days"] == 2
    with_holiday = ask(client, employee, "2026-12-24", "2026-12-26").json()  # Thursday, Friday 25th (holiday), Saturday
    assert with_holiday["days"] == 2
    only_off = ask(client, employee, "2026-12-27", "2026-12-27")  # a Sunday
    assert only_off.status_code == 422 and "no working days" in only_off.json()["detail"]


def test_request_validation(client, employee):
    assert ask(client, employee, "2026-12-23", "2026-12-21").status_code == 422  # ends before it starts
    assert ask(client, employee, "2026-12-30", "2027-01-04").status_code == 422  # spans two years
    assert ask(client, employee, "2026-12-21", "2026-12-22", leave_type="holiday").status_code == 422
    assert ask(client, employee, "2026-12-21", "2026-12-22").status_code == 201
    clash = ask(client, employee, "2026-12-22", "2026-12-23")
    assert clash.status_code == 409 and "already have" in clash.json()["detail"]


def test_request_cannot_exceed_the_quota(client, employee):
    too_many = ask(client, employee, "2027-01-04", "2027-01-16", leave_type="sick")  # 12 working days, quota 8
    assert too_many.status_code == 422 and "8 left" in too_many.json()["detail"]
    assert ask(client, employee, "2027-01-04", "2027-01-09", leave_type="sick").status_code == 201  # 6 days
    assert balance(client, employee, "sick", 2027)["remaining"] == 2
    assert ask(client, employee, "2027-01-11", "2027-01-13", leave_type="sick").status_code == 422  # 3 more is too many


# ------------------------------------------------------------------ who may decide


def test_only_approvers_in_scope_decide(client, employee, manager_lhr, hr, admin):
    leave = ask(client, employee, "2026-12-21", "2026-12-22").json()
    approve = f"{REQUESTS}/{leave['id']}/approve"
    assert client.post(approve, json={}, headers=employee).status_code == 403
    assert client.post(approve, json={}, headers=auth_headers(client, "manager.karachi@dempo.test")).status_code == 404  # other branch
    assert client.post(approve, json={}, headers=hr).status_code == 200
    assert client.post(approve, json={}, headers=manager_lhr).status_code == 409  # already decided


def test_nobody_approves_their_own_leave(client, hr, admin):
    mine = ask(client, hr, "2026-12-21", "2026-12-21").json()
    assert client.post(f"{REQUESTS}/{mine['id']}/approve", json={}, headers=hr).status_code == 409
    assert client.post(f"{REQUESTS}/{mine['id']}/approve", json={}, headers=admin).status_code == 200


def test_rejection_needs_a_comment(client, employee, manager_lhr):
    leave = ask(client, employee, "2026-12-21", "2026-12-22").json()
    reject = f"{REQUESTS}/{leave['id']}/reject"
    assert client.post(reject, json={}, headers=manager_lhr).status_code == 422
    assert client.post(reject, json={"comment": "no"}, headers=manager_lhr).status_code == 422
    done = client.post(reject, json={"comment": "Team is short that week"}, headers=manager_lhr)
    assert done.status_code == 200 and done.json()["status"] == "rejected"
    assert balance(client, employee)["pending"] == 0 and balance(client, employee)["used"] == 0  # a rejection frees the days


def test_approval_rechecks_the_balance(client, employee, hr, manager_lhr):
    first = ask(client, employee, "2027-01-04", "2027-01-09", leave_type="sick").json()  # 6 days
    client.put(f"{API}/leave/policy", json={"policies": [{"leave_type": "sick", "yearly_days": 4}]}, headers=hr)  # quota cut afterwards
    blocked = client.post(f"{REQUESTS}/{first['id']}/approve", json={}, headers=manager_lhr)
    assert blocked.status_code == 422 and "left" in blocked.json()["detail"]


# ------------------------------------------------------------------ cancel


def test_employee_cancels_a_pending_request(client, employee, manager_lhr):
    leave = ask(client, employee, "2026-12-21", "2026-12-22").json()
    cancelled = client.post(f"{REQUESTS}/{leave['id']}/cancel", headers=employee)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert balance(client, employee)["pending"] == 0
    assert client.post(f"{REQUESTS}/{leave['id']}/approve", json={}, headers=manager_lhr).status_code == 409


def test_cancel_rules(client, employee, manager_lhr, hr, clock):
    clock.set("2026-12-14 10:00")
    future = ask(client, employee, "2026-12-21", "2026-12-22").json()
    client.post(f"{REQUESTS}/{future['id']}/approve", json={}, headers=manager_lhr)
    assert client.post(f"{REQUESTS}/{future['id']}/cancel", headers=hr).status_code == 404  # only the owner
    assert client.post(f"{REQUESTS}/{future['id']}/cancel", headers=employee).status_code == 200  # approved but not started
    assert balance(client, employee)["used"] == 0  # the days come back

    past = ask(client, employee, "2026-12-09", "2026-12-09").json()
    client.post(f"{REQUESTS}/{past['id']}/approve", json={}, headers=manager_lhr)
    assert client.post(f"{REQUESTS}/{past['id']}/cancel", headers=employee).status_code == 409  # already taken


# ------------------------------------------------------------------ lists, balances, absences


def test_lists_and_balances_follow_scope(client, employee, manager_lhr, hr, admin):
    ask(client, employee, "2026-12-21", "2026-12-22")
    ask(client, hr, "2026-12-23", "2026-12-23")
    assert client.get(REQUESTS, headers=employee).json()["total"] == 1
    assert client.get(REQUESTS, headers=hr).json()["total"] == 2
    assert client.get(f"{REQUESTS}?status=approved", headers=hr).json()["total"] == 0
    assert client.get(f"{REQUESTS}?status=pending&year=2026", headers=manager_lhr).json()["total"] == 2
    assert client.get(REQUESTS, headers=auth_headers(client, "manager.karachi@dempo.test")).json()["total"] == 0

    person = find_employee(client, admin, "employee@dempo.test")
    assert balance(client, manager_lhr, employee_id=person["id"])["quota"] == 14
    other = find_employee(client, admin, "ahmed.hassan@dempo.test")
    assert client.get(f"{API}/leave/balance?employee_id={other['id']}", headers=employee).status_code == 404


def test_approved_leave_replaces_absent_marks(client, employee, hr, manager_lhr):
    person = find_employee(client, hr, "employee@dempo.test")
    client.post(f"{API}/attendance/close-day?date=2026-12-09", headers=hr)  # everyone is marked absent for the 9th
    before = client.get(f"{API}/attendance?status=absent&from=2026-12-09&to=2026-12-09&employee_id={person['id']}", headers=hr).json()
    assert before["total"] == 1

    leave = ask(client, employee, "2026-12-09", "2026-12-09", leave_type="sick").json()
    client.post(f"{REQUESTS}/{leave['id']}/approve", json={}, headers=manager_lhr)
    after = client.get(f"{API}/attendance?status=absent&from=2026-12-09&to=2026-12-09&employee_id={person['id']}", headers=hr).json()
    assert after["total"] == 0
    assert client.get(f"{API}/attendance/daily?date=2026-12-09", headers=hr).json()["totals"]["leave"] == 1


def test_leave_days_are_not_marked_absent_at_close_of_day(client, employee, hr, manager_lhr):
    leave = ask(client, employee, "2026-12-08", "2026-12-08", leave_type="casual").json()
    client.post(f"{REQUESTS}/{leave['id']}/approve", json={}, headers=manager_lhr)
    closed = client.post(f"{API}/attendance/close-day?date=2026-12-08", headers=hr).json()
    assert closed["absent_marked"] == 22  # 23 active employees minus the one on leave
