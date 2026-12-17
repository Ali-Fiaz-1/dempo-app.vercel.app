"""My Wallet, team chat, games, task summary."""

import json

from tests.helpers import API, find_employee, find_user


def test_salary_is_hidden_from_managers_and_feeds_the_wallet(client, hr, manager_lhr, employee):
    hira = find_employee(client, hr, "employee@dempo.test")
    r = client.patch(f"{API}/employees/{hira['id']}", json={"monthly_salary": "90000"}, headers=hr)
    assert r.status_code == 200 and r.json()["monthly_salary"] == "90000.00"
    assert client.get(f"{API}/employees/{hira['id']}", headers=hr).json()["monthly_salary"] == "90000.00"
    assert client.get(f"{API}/employees/{hira['id']}", headers=manager_lhr).json()["monthly_salary"] is None  # not for managers
    w = client.get(f"{API}/wallet", headers=employee)
    assert w.status_code == 200, w.text
    body = w.json()
    assert body["monthly_salary"] == "90000.00" and body["working_days"] >= 20
    assert body["absent_days"] >= 0 and body["estimated_take_home"] is not None
    assert float(body["estimated_take_home"]) <= 90000 and "estimate" in body["note"].lower()
    assert set(body["tasks"]) == {"todo", "in_progress", "review", "done", "total", "overdue"}
    assert client.get(f"{API}/wallet?month=2026-13", headers=employee).status_code == 422
    assert client.get(f"{API}/wallet?month=2026-11", headers=employee).json()["month"] == "2026-11"
    # an employee cannot set a salary
    assert client.patch(f"{API}/employees/{hira['id']}", json={"monthly_salary": "1"}, headers=employee).status_code == 403


def test_wallet_deducts_one_day_per_absent_day(client, hr, employee):
    hira = find_employee(client, hr, "employee@dempo.test")
    client.patch(f"{API}/employees/{hira['id']}", json={"monthly_salary": "60000"}, headers=hr)
    w = client.get(f"{API}/wallet?month=2026-11", headers=employee).json()  # a finished month, nobody checked in: all working days absent
    per_day = float(w["pay_per_day"])
    assert abs(per_day * w["working_days"] - 60000) < w["working_days"]  # rounding only
    assert abs(float(w["deduction"]) - per_day * w["absent_days"]) < 0.02
    assert float(w["estimated_take_home"]) == max(0.0, 60000 - float(w["deduction"]))


def test_chat_channels_dm_privacy_and_delete(client, hr, employee, manager_lhr, admin):
    a = client.post(f"{API}/chat/messages", json={"channel": "all", "body": "  Hello team  "}, headers=employee)
    assert a.status_code == 201 and a.json()["body"] == "Hello team" and a.json()["mine"] is True
    assert [m["body"] for m in client.get(f"{API}/chat/messages?channel=all", headers=hr).json()] == ["Hello team"]
    # branch chat is for one branch
    client.post(f"{API}/chat/messages", json={"channel": "branch", "body": "Lahore only"}, headers=manager_lhr)
    assert any(m["body"] == "Lahore only" for m in client.get(f"{API}/chat/messages?channel=branch", headers=employee).json())
    # direct messages are private, even from the Super Admin
    hira = find_user(client, hr, "employee@dempo.test")
    dm = client.post(f"{API}/chat/messages", json={"channel": "dm", "recipient_id": hira["id"], "body": "private"}, headers=hr)
    assert dm.status_code == 201
    sana = find_user(client, admin, "hr@dempo.test")
    assert [m["body"] for m in client.get(f"{API}/chat/messages?channel=dm&with_user={sana['id']}", headers=employee).json()] == ["private"]
    assert client.get(f"{API}/chat/messages?channel=dm&with_user={hira['id']}", headers=admin).json() == []
    assert client.delete(f"{API}/chat/messages/{dm.json()['id']}", headers=admin).status_code == 404
    # others cannot delete my message; HR can delete a public one; a message cannot be empty or too long
    assert client.delete(f"{API}/chat/messages/{a.json()['id']}", headers=manager_lhr).status_code == 404
    assert client.delete(f"{API}/chat/messages/{a.json()['id']}", headers=hr).status_code == 204
    assert client.post(f"{API}/chat/messages", json={"channel": "all", "body": "   "}, headers=employee).status_code == 422
    assert client.post(f"{API}/chat/messages", json={"channel": "all", "body": "x" * 1001}, headers=employee).status_code == 422
    people = client.get(f"{API}/chat/people", headers=employee).json()
    assert people and all(p["id"] != hira["id"] for p in people)


def test_chat_slows_down_a_flood(client, employee):
    codes = [client.post(f"{API}/chat/messages", json={"channel": "all", "body": f"m{i}"}, headers=employee).status_code for i in range(12)]
    assert codes[:8] == [201] * 8 and 429 in codes


def test_game_scores_keep_the_best_and_rank(client, employee, hr):
    first = client.post(f"{API}/games/score", json={"game": "snake", "score": 40}, headers=employee).json()
    assert first["my_best"] == 40 and first["my_plays"] == 1
    again = client.post(f"{API}/games/score", json={"game": "snake", "score": 10}, headers=employee).json()
    assert again["my_best"] == 40 and again["my_plays"] == 2
    client.post(f"{API}/games/score", json={"game": "snake", "score": 90}, headers=hr)
    top = [e for b in client.get(f"{API}/games", headers=employee).json() if b["game"] == "snake" for e in b["top"]]
    assert [e["best"] for e in top] == [90, 40] and top[1]["mine"] is True
    assert client.post(f"{API}/games/score", json={"game": "pong", "score": 1}, headers=employee).status_code == 422
    assert client.post(f"{API}/games/score", json={"game": "snake", "score": -5}, headers=employee).status_code == 422


def test_nickname_and_task_summary_and_privacy(client, employee, hr):
    me = client.patch(f"{API}/auth/me", json={"nickname": "Hiro"}, headers=employee).json()
    assert me["nickname"] == "Hiro"
    s = client.get(f"{API}/tasks/summary", headers=employee)
    assert s.status_code == 200 and {"todo", "in_progress", "review", "done", "total", "overdue", "month"} <= set(s.json())
    client.post(f"{API}/chat/messages", json={"channel": "all", "body": "export me"}, headers=employee)
    mine = json.loads(client.get(f"{API}/auth/me/data", headers=employee).content)
    assert any(m["body"] == "export me" for m in mine["chat_messages_sent"])
