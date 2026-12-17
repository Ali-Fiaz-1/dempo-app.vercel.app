"""The shift roster (planned shifts and rest days) and swaps between colleagues."""

import uuid
from datetime import time, timedelta

import pytest
from sqlalchemy import select

from app.models import Employee, RosterEntry, Shift
from app.services import attendance_service as att
from tests.helpers import API


@pytest.fixture()
def lahore(db_session):
    """Hira (employee), Usman (manager) and a second shift, as plain ids."""
    with db_session() as db:
        hira = db.scalar(select(Employee).where(Employee.full_name == "Hira Javed"))
        usman = db.scalar(select(Employee).where(Employee.email == "manager.lahore@dempo.test"))
        general = hira.shift
        evening = Shift(branch_id=hira.branch_id, name="Evening", start_time=time(14, 0), end_time=time(22, 0), grace_minutes=10, break_allowance_minutes=60)
        db.add(evening)
        db.commit()
        return {"hira": str(hira.id), "usman": str(usman.id), "general": str(general.id), "evening": str(evening.id)}


def _future(days=3):
    return att.today_local() + timedelta(days=days)


def _put(client, headers, ids, dates, **kw):
    return client.put(f"{API}/roster", headers=headers, json={"employee_ids": ids, "dates": [str(d) for d in dates], **kw})


def _plan(client, headers, emp_id, day):
    body = client.get(f"{API}/roster", params={"start": str(day), "end": str(day)}, headers=headers).json()
    return next(r for r in body["rows"] if r["employee_id"] == emp_id)["days"][0]


def test_planning_changes_the_day_and_only_from_today(client, manager_lhr, lahore):
    day = _future()
    r = _put(client, manager_lhr, [lahore["hira"]], [day], shift_id=lahore["evening"])
    assert r.status_code == 200, r.text
    plan = _plan(client, manager_lhr, lahore["hira"], day)
    assert plan["source"] == "roster" and plan["shift"]["name"] == "Evening" and plan["works"] is True
    # a rest day, then back to the usual shift
    _put(client, manager_lhr, [lahore["hira"]], [day], shift_id=None)
    plan = _plan(client, manager_lhr, lahore["hira"], day)
    assert plan["works"] is False and plan["shift"] is None
    _put(client, manager_lhr, [lahore["hira"]], [day], clear=True)
    assert _plan(client, manager_lhr, lahore["hira"], day)["source"] == "usual"
    # the past is never rewritten
    assert _put(client, manager_lhr, [lahore["hira"]], [att.today_local() - timedelta(days=1)], shift_id=lahore["evening"]).status_code == 422


def test_only_planners_and_own_branch(client, employee, manager_khi, manager_lhr, lahore):
    day = _future()
    assert _put(client, employee, [lahore["hira"]], [day], shift_id=lahore["evening"]).status_code == 403
    assert _put(client, manager_khi, [lahore["hira"]], [day], shift_id=lahore["evening"]).status_code == 404  # not their branch
    assert client.get(f"{API}/roster", params={"start": str(day), "end": str(day)}, headers=employee).status_code == 200


def test_the_planned_shift_drives_the_attendance_rules(db_session, lahore):
    day = att.today_local()
    with db_session() as db:
        hira = db.get(Employee, uuid.UUID(lahore["hira"]))
        assert att.shift_on(hira, day).name == "General"
        db.add(RosterEntry(employee_id=hira.id, work_date=day, shift_id=uuid.UUID(lahore["evening"])))
        db.commit()
        att.forget_roster(db)
        assert att.shift_on(hira, day).name == "Evening"
        # a planned rest day is "off" even on a normal working day
        entry = db.scalar(select(RosterEntry).where(RosterEntry.employee_id == hira.id))
        entry.shift_id = None
        db.commit()
        att.forget_roster(db)
        assert att.shift_on(hira, day) is None and att.works_on(hira, day) is False
        assert att.derive_status(employee=hira, record=None, day=day, today=day, leave_type=None, holiday=None) == "off"


def test_swap_flow_partner_agrees_then_manager_approves(client, employee, manager_lhr, admin, lahore):
    day = _future(5)
    _put(client, manager_lhr, [lahore["hira"]], [day], shift_id=lahore["general"])
    _put(client, manager_lhr, [lahore["usman"]], [day], shift_id=lahore["evening"])
    swap = client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(day), "reason": "Family event"}, headers=employee)
    assert swap.status_code == 201, swap.text
    sid = swap.json()["id"]
    assert swap.json()["status"] == "pending_partner"
    # a second swap on that day is refused while this one is waiting
    assert client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(day)}, headers=employee).status_code == 409
    # the requester cannot answer for the colleague; a manager cannot approve before the colleague agrees
    assert client.post(f"{API}/roster/swaps/{sid}/answer", json={"accept": True}, headers=employee).status_code == 404
    assert client.post(f"{API}/roster/swaps/{sid}/approve", json={}, headers=admin).status_code == 409
    answered = client.post(f"{API}/roster/swaps/{sid}/answer", json={"accept": True}, headers=manager_lhr)
    assert answered.json()["status"] == "pending_manager"
    # the colleague who is part of the swap cannot approve it
    assert client.post(f"{API}/roster/swaps/{sid}/approve", json={}, headers=manager_lhr).status_code in (409, 403)
    done = client.post(f"{API}/roster/swaps/{sid}/approve", json={"comment": "ok"}, headers=admin)
    assert done.status_code == 200 and done.json()["status"] == "approved"
    assert _plan(client, admin, lahore["hira"], day)["shift"]["name"] == "Evening"
    assert _plan(client, admin, lahore["usman"], day)["shift"]["name"] == "General"


def test_swap_rules_and_decline(client, employee, manager_lhr, lahore):
    day = _future(6)
    # same plan: nothing to swap
    assert client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(day)}, headers=employee).status_code == 422
    # not in the past, not with yourself
    assert client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(att.today_local())}, headers=employee).status_code == 422
    assert client.post(f"{API}/roster/swaps", json={"partner_id": lahore["hira"], "work_date": str(day)}, headers=employee).status_code == 422
    _put(client, manager_lhr, [lahore["usman"]], [day], shift_id=lahore["evening"])
    sid = client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(day)}, headers=employee).json()["id"]
    declined = client.post(f"{API}/roster/swaps/{sid}/answer", json={"accept": False}, headers=manager_lhr).json()
    assert declined["status"] == "rejected" and "Declined" in declined["decision_comment"]
    # cancel works on a waiting request
    sid2 = client.post(f"{API}/roster/swaps", json={"partner_id": lahore["usman"], "work_date": str(day)}, headers=employee).json()["id"]
    assert client.post(f"{API}/roster/swaps/{sid2}/cancel", headers=employee).json()["status"] == "cancelled"
    assert any(s["id"] == sid for s in client.get(f"{API}/roster/swaps", headers=employee).json())
