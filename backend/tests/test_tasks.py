"""TASK-01 to 05: create and assign, board moves, comments, attachments, overdue, reminders and statistics."""

import io

from tests.conftest import auth_headers
from tests.helpers import API, find_employee

TASKS = f"{API}/tasks"
PDF = b"%PDF-1.4 test file"


def hira(client, admin):
    return find_employee(client, admin, "employee@dempo.test")


def create(client, headers, assignee_id, due="2026-12-18T18:00", **extra):
    body = {"title": "Build login screen", "description": "Use the design", "assignee_id": assignee_id, "due_at": due, "priority": "high", **extra}
    return client.post(TASKS, json=body, headers=headers)


def move(client, headers, task_id, to, comment=None):
    return client.post(f"{TASKS}/{task_id}/move", json={"to": to, "comment": comment}, headers=headers)


def notifications(client, headers, tab="all"):
    return client.get(f"{API}/notifications?tab={tab}", headers=headers).json()["items"]


# ------------------------------------------------------------------ create, see, scope


def test_manager_creates_task_and_assignee_sees_it(client, admin, manager_lhr, employee, hr, manager_khi, clock):
    clock.set("2026-12-16 10:00")
    target = hira(client, admin)
    created = create(client, manager_lhr, target["id"])
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["status"] == "todo" and task["priority"] == "high" and task["assignee"]["full_name"] == "Hira Javed"
    assert task["due_local"] == "2026-12-18 18:00" and task["due_at"] == "2026-12-18T13:00:00Z"
    assert task["created_by"]["full_name"] == "Usman Tariq" and task["can_edit"] is True and task["allowed_moves"] == []

    mine = client.get(TASKS, headers=employee).json()
    assert [t["id"] for t in mine["items"]] == [task["id"]]
    assert mine["items"][0]["allowed_moves"] == ["in_progress"] and mine["items"][0]["can_edit"] is False
    assert any(n["kind"] == "task_assigned" and n["link"] == f"/tasks/{task['id']}" for n in notifications(client, employee))

    assert client.get(f"{TASKS}/{task['id']}", headers=hr).status_code == 200  # HR views
    assert client.get(f"{TASKS}/{task['id']}", headers=manager_khi).status_code == 404  # other branch
    assert create(client, manager_khi, target["id"]).status_code == 404
    assert create(client, employee, target["id"]).status_code == 403
    assert create(client, hr, target["id"]).status_code == 403
    assert create(client, manager_lhr, target["id"], due="2026-12-15T10:00").status_code == 422  # in the past


def test_manager_edits_and_deletes(client, admin, manager_lhr, employee, clock):
    clock.set("2026-12-16 10:00")
    task = create(client, manager_lhr, hira(client, admin)["id"]).json()
    edited = client.patch(f"{TASKS}/{task['id']}", json={"title": "Build the login screen", "priority": "low", "due_at": "2026-12-19T12:00"}, headers=manager_lhr)
    assert edited.status_code == 200 and edited.json()["priority"] == "low" and edited.json()["due_local"] == "2026-12-19 12:00"
    assert client.patch(f"{TASKS}/{task['id']}", json={"title": "Mine now"}, headers=employee).status_code == 403
    other = find_employee(client, admin, "ahmed.hassan@dempo.test")
    assert client.patch(f"{TASKS}/{task['id']}", json={"assignee_id": other["id"]}, headers=manager_lhr).json()["assignee"]["full_name"] == "Ahmed Hassan"
    assert client.get(f"{TASKS}/{task['id']}", headers=employee).status_code == 404  # no longer hers
    assert client.delete(f"{TASKS}/{task['id']}", headers=manager_lhr).status_code == 204
    assert client.get(f"{TASKS}/{task['id']}", headers=manager_lhr).status_code == 404


# ------------------------------------------------------------------ board moves


def test_board_moves_and_approval(client, admin, manager_lhr, employee, clock):
    clock.set("2026-12-16 10:00")
    task = create(client, manager_lhr, hira(client, admin)["id"]).json()
    tid = task["id"]
    assert move(client, manager_lhr, tid, "in_progress").status_code == 409  # only the assignee starts it
    assert move(client, employee, tid, "review").status_code == 409  # must start first
    started = move(client, employee, tid, "in_progress")
    assert started.status_code == 200 and started.json()["status"] == "in_progress" and started.json()["started_at"]
    assert move(client, employee, tid, "done").status_code == 409  # no skipping Review

    clock.set("2026-12-17 16:00")
    sent = move(client, employee, tid, "review").json()  # "Mark as Completed"
    assert sent["status"] == "review" and sent["allowed_moves"] == []
    assert any(n["kind"] == "task_review" for n in notifications(client, manager_lhr))
    assert move(client, employee, tid, "done").status_code == 403  # cannot approve own task

    returned = move(client, manager_lhr, tid, "in_progress", comment="Please add the error message")
    assert returned.status_code == 200 and returned.json()["comments"][-1]["body"] == "Please add the error message"
    assert any(n["kind"] == "task_returned" and n["body"] == "Please add the error message" for n in notifications(client, employee))

    move(client, employee, tid, "review")
    assert move(client, manager_lhr, tid, "todo").status_code == 409
    done = move(client, manager_lhr, tid, "done").json()
    assert done["status"] == "done" and done["completed_on_time"] is True and done["completed_at"] and not done["is_overdue"]
    assert any(n["kind"] == "task_approved" for n in notifications(client, employee))
    assert client.patch(f"{TASKS}/{tid}", json={"title": "Changed"}, headers=manager_lhr).status_code == 409


def test_manager_cannot_approve_own_task(client, admin, manager_lhr, clock):
    clock.set("2026-12-16 10:00")
    usman = find_employee(client, admin, "manager.lahore@dempo.test")
    tid = create(client, admin, usman["id"]).json()["id"]
    move(client, manager_lhr, tid, "in_progress")
    assert move(client, manager_lhr, tid, "review").json()["allowed_moves"] == []
    assert move(client, manager_lhr, tid, "done").status_code == 403
    assert move(client, admin, tid, "done").json()["status"] == "done"


# ------------------------------------------------------------------ comments and attachments


def test_comments_visible_to_everyone_with_access(client, admin, manager_lhr, employee, hr, clock):
    clock.set("2026-12-16 10:00")
    tid = create(client, manager_lhr, hira(client, admin)["id"]).json()["id"]
    added = client.post(f"{TASKS}/{tid}/comments", json={"body": "Which colours?"}, headers=employee)
    assert added.status_code == 201 and added.json()["author"]["full_name"] == "Hira Javed" and added.json()["created_at"].endswith("Z")
    for headers in (manager_lhr, hr, admin):
        detail = client.get(f"{TASKS}/{tid}", headers=headers).json()
        assert detail["comment_count"] == 1 and detail["comments"][0]["body"] == "Which colours?"
    assert any(n["kind"] == "task_comment" for n in notifications(client, manager_lhr))
    assert not any(n["kind"] == "task_comment" for n in notifications(client, employee))  # not told about own comment


def test_attachments(client, admin, manager_lhr, employee, manager_khi, clock):
    clock.set("2026-12-16 10:00")
    tid = create(client, manager_lhr, hira(client, admin)["id"]).json()["id"]
    url = f"{TASKS}/{tid}/attachments"
    first = client.post(url, files={"file": ("brief.pdf", io.BytesIO(PDF), "application/pdf")}, headers=manager_lhr)
    assert first.status_code == 201, first.text
    assert client.post(url, files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")}, headers=manager_lhr).status_code == 422
    assert client.post(url, files={"file": ("fake.pdf", io.BytesIO(b"MZ..."), "application/pdf")}, headers=manager_lhr).status_code == 422
    mine = client.post(url, files={"file": ("work.pdf", io.BytesIO(PDF), "application/pdf")}, headers=employee)
    assert mine.status_code == 201  # the assignee may attach too
    for i in range(3):
        assert client.post(url, files={"file": (f"f{i}.pdf", io.BytesIO(PDF), "application/pdf")}, headers=manager_lhr).status_code == 201
    sixth = client.post(url, files={"file": ("f6.pdf", io.BytesIO(PDF), "application/pdf")}, headers=manager_lhr)
    assert sixth.status_code == 409 and "at most 5" in sixth.json()["detail"]

    download = client.get(f"{url}/{first.json()['id']}/download", headers=employee)
    assert download.status_code == 200 and download.content == PDF
    assert client.get(f"{url}/{first.json()['id']}/download", headers=manager_khi).status_code == 404
    assert client.delete(f"{url}/{first.json()['id']}", headers=employee).status_code == 403  # not hers
    assert client.delete(f"{url}/{mine.json()['id']}", headers=employee).status_code == 204
    assert len(client.get(f"{TASKS}/{tid}", headers=employee).json()["attachments"]) == 4


# ------------------------------------------------------------------ overdue, reminder, statistics


def test_overdue_and_due_reminder(client, admin, manager_lhr, employee, clock):
    clock.set("2026-12-16 10:00")
    tid = create(client, manager_lhr, hira(client, admin)["id"], due="2026-12-17T18:00").json()["id"]
    assert not [n for n in notifications(client, employee, "reminders") if n["kind"] == "task_due"]  # 32 hours before

    clock.set("2026-12-16 19:00")  # 23 hours before
    reminders = [n for n in notifications(client, employee, "reminders") if n["kind"] == "task_due"]
    assert len(reminders) == 1 and reminders[0]["category"] == "reminder" and "17 Dec 2026, 6:00 PM" in reminders[0]["body"]
    assert len([n for n in notifications(client, employee, "reminders") if n["kind"] == "task_due"]) == 1  # only once

    clock.set("2026-12-18 09:00")
    task = client.get(f"{TASKS}/{tid}", headers=employee).json()
    assert task["is_overdue"] is True
    assert client.get(f"{TASKS}?overdue=true", headers=manager_lhr).json()["total"] == 1
    assert client.get(f"{TASKS}?overdue=false", headers=manager_lhr).json()["total"] == 0


def test_stats_completed_and_on_time(client, admin, manager_lhr, employee, clock):
    clock.set("2026-12-16 10:00")
    target = hira(client, admin)["id"]
    early = create(client, manager_lhr, target, due="2026-12-16T18:00").json()["id"]
    late = create(client, manager_lhr, target, due="2026-12-16T12:00").json()["id"]
    create(client, manager_lhr, target, due="2026-12-20T18:00")
    for tid in (early, late):
        move(client, employee, tid, "in_progress")
    clock.set("2026-12-16 15:00")
    for tid in (early, late):
        move(client, employee, tid, "review")
        move(client, manager_lhr, tid, "done")

    stats = client.get(f"{TASKS}/stats", headers=employee).json()
    assert stats["total"] == 3 and stats["completed"] == 2 and stats["completed_pct"] == 66.7
    assert stats["on_time"] == 1 and stats["on_time_pct"] == 50.0 and stats["by_status"]["todo"] == 1
    assert client.get(f"{TASKS}/{late}", headers=employee).json()["completed_on_time"] is False
    period = client.get(f"{TASKS}/stats?employee_id={target}&due_from=2026-12-20T00:00", headers=manager_lhr).json()
    assert period["total"] == 1 and period["completed_pct"] == 0.0 and period["on_time_pct"] is None
    khi = auth_headers(client, "manager.karachi@dempo.test")
    assert client.get(f"{TASKS}/stats", headers=khi).json()["total"] == 0
