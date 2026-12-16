"""Part 3.4: live screen and webcam viewing. The employee must accept; either side can stop."""

from tests.helpers import API, find_employee

V = f"{API}/view-sessions"


def target(client, admin, email="employee@dempo.test"):
    return find_employee(client, admin, email)["id"]


def ask(client, headers, employee_id, kind="screen"):
    return client.post(V, json={"employee_id": employee_id, "kind": kind}, headers=headers)


def test_manager_asks_and_employee_sees_the_request(client, admin, manager_lhr, employee):
    emp = target(client, admin)
    r = ask(client, manager_lhr, emp)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "requested" and body["you_are"] == "viewer" and body["kind"] == "screen" and body["expires_in"] > 0
    incoming = client.get(f"{V}/incoming", headers=employee).json()
    assert len(incoming) == 1 and incoming[0]["id"] == body["id"] and incoming[0]["you_are"] == "employee"
    assert incoming[0]["viewer_name"]
    note = client.get(f"{API}/notifications?tab=alerts", headers=employee).json()["items"]
    assert any(n["kind"] == "view_request" for n in note)


def test_employee_and_hr_cannot_ask(client, admin, hr, employee):
    emp = target(client, admin)
    assert ask(client, employee, emp).status_code == 403
    assert ask(client, hr, emp).status_code == 403


def test_manager_cannot_watch_another_branch_or_themselves(client, admin, manager_khi, manager_lhr):
    assert ask(client, manager_khi, target(client, admin)).status_code == 404
    me = find_employee(client, admin, "manager.lahore@dempo.test")["id"]
    assert ask(client, manager_lhr, me).status_code == 400


def test_one_open_request_per_employee(client, admin, manager_lhr):
    emp = target(client, admin)
    assert ask(client, manager_lhr, emp).status_code == 201
    assert ask(client, admin, emp, "webcam").status_code == 409


def test_nothing_is_shared_until_accept(client, admin, manager_lhr, employee):
    emp = target(client, admin)
    sid = ask(client, manager_lhr, emp).json()["id"]
    offer = {"type": "offer", "data": {"sdp": "x"}}
    assert client.post(f"{V}/{sid}/signal", json=offer, headers=employee).status_code == 409
    assert client.post(f"{V}/{sid}/accept", headers=manager_lhr).status_code == 403  # the viewer cannot accept for them


def test_full_flow_accept_signals_end_and_audit(client, admin, manager_lhr, employee):
    emp = target(client, admin)
    sid = ask(client, manager_lhr, emp, "webcam").json()["id"]
    assert client.post(f"{V}/{sid}/accept", headers=employee).json()["status"] == "accepted"
    assert client.post(f"{V}/{sid}/signal", json={"type": "offer", "data": {"sdp": "o"}}, headers=employee).status_code == 204
    # the offer comes from the employee only, the answer from the viewer only
    assert client.post(f"{V}/{sid}/signal", json={"type": "offer", "data": {}}, headers=manager_lhr).status_code == 400
    assert client.post(f"{V}/{sid}/signal", json={"type": "answer", "data": {}}, headers=employee).status_code == 400
    seen = client.get(f"{V}/{sid}", headers=manager_lhr).json()
    assert [s["type"] for s in seen["signals"]] == ["offer"] and seen["ice_servers"] and seen["status"] == "accepted"
    assert client.post(f"{V}/{sid}/signal", json={"type": "answer", "data": {"sdp": "a"}}, headers=manager_lhr).status_code == 204
    assert client.post(f"{V}/{sid}/signal", json={"type": "candidate", "data": {"c": 1}}, headers=manager_lhr).status_code == 204
    news = client.get(f"{V}/{sid}?after=1", headers=employee).json()["signals"]
    assert [(s["n"], s["sender"], s["type"]) for s in news] == [(2, "viewer", "answer"), (3, "viewer", "candidate")]
    # the employee can always stop it
    ended = client.post(f"{V}/{sid}/end", headers=employee).json()
    assert ended["status"] == "ended" and ended["ended_reason"] == "employee" and ended["signals"] == []
    assert client.get(f"{V}/incoming", headers=employee).json() == []
    actions = [a["action"] for a in client.get(f"{API}/audit-logs?page_size=50", headers=admin).json()["items"]]
    assert {"view_requested", "view_accepted", "view_ended"} <= set(actions)
    # a new request is possible again
    assert ask(client, manager_lhr, emp).status_code == 201


def test_decline_tells_the_viewer(client, admin, manager_lhr, employee):
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    assert client.post(f"{V}/{sid}/decline", headers=employee).json()["status"] == "declined"
    assert client.get(f"{V}/{sid}", headers=manager_lhr).json()["status"] == "declined"
    assert client.post(f"{V}/{sid}/accept", headers=employee).status_code == 409
    assert any(n["kind"] == "view_declined" for n in client.get(f"{API}/notifications", headers=manager_lhr).json()["items"])


def test_unanswered_request_expires_and_viewer_can_withdraw(client, admin, manager_lhr, employee, clock):
    emp = target(client, admin)
    clock.set("2026-12-16 10:00:00")
    sid = ask(client, manager_lhr, emp).json()["id"]
    clock.set("2026-12-16 10:01:30")
    assert client.get(f"{V}/{sid}", headers=manager_lhr).json()["status"] == "expired"
    assert client.get(f"{V}/incoming", headers=employee).json() == []
    sid2 = ask(client, manager_lhr, emp).json()["id"]
    assert client.post(f"{V}/{sid2}/end", headers=manager_lhr).json()["ended_reason"] == "viewer"


def test_a_view_that_goes_quiet_is_closed(client, admin, manager_lhr, employee, clock):
    clock.set("2026-12-16 10:00:00")
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    client.post(f"{V}/{sid}/accept", headers=employee)
    clock.set("2026-12-16 10:00:30")
    assert client.get(f"{V}/{sid}", headers=manager_lhr).json()["status"] == "accepted"  # a sign of life
    clock.set("2026-12-16 10:01:30")  # 60 s of silence from both sides
    closed = client.get(f"{V}/{sid}", headers=manager_lhr).json()
    assert closed["status"] == "ended" and closed["ended_reason"] == "lost"


def test_strangers_cannot_read_or_signal(client, admin, manager_lhr, manager_khi, employee):
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    assert client.get(f"{V}/{sid}", headers=manager_khi).status_code == 404
    assert client.post(f"{V}/{sid}/end", headers=manager_khi).status_code == 404


def test_history_shows_who_asked(client, admin, manager_lhr, employee):
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    client.post(f"{V}/{sid}/decline", headers=employee)
    rows = client.get(f"{V}/mine", headers=employee).json()
    assert len(rows) == 1 and rows[0]["status"] == "declined" and rows[0]["viewer_name"]
    assert client.get(f"{V}/mine", headers=manager_lhr).json() == []


def test_audit_times_are_sent_as_utc(client, admin):
    item = client.get(f"{API}/audit-logs?page_size=1", headers=admin).json()["items"][0]
    assert item["created_at"].endswith("Z")


def test_device_that_cannot_share_answers_at_once(client, admin, manager_lhr, employee):
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    r = client.post(f"{V}/{sid}/decline", json={"reason": "not_supported"}, headers=employee)
    assert r.json()["status"] == "declined" and r.json()["ended_reason"] == "not_supported"
    titles = [n["title"] for n in client.get(f"{API}/notifications", headers=manager_lhr).json()["items"] if n["kind"] == "view_declined"]
    assert titles and "cannot share" in titles[0]


def test_ice_servers_only_while_live(client, admin, manager_lhr, employee):
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    assert client.get(f"{V}/{sid}", headers=manager_lhr).json()["ice_servers"] == []
    live = client.post(f"{V}/{sid}/accept", headers=employee).json()
    assert live["ice_servers"][0]["urls"] and live["relay"] is False


def test_cloudflare_turn_credentials_are_used_and_cached(monkeypatch, client, admin, manager_lhr, employee):
    import io
    import json

    from app.core.config import settings
    from app.services import turn

    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, request.headers.get("Authorization")))
        assert request.get_header("User-agent") == "dempo-backend/1.0"  # Cloudflare blocks Python's default client name
        body = {"iceServers": [{"urls": ["stun:stun.cloudflare.com:3478"]},
                               {"urls": ["turn:turn.cloudflare.com:3478?transport=udp"], "username": "u1", "credential": "c1"}]}
        return io.BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(settings, "cloudflare_turn_key_id", " key123\nkey123")  # pasted twice, with a space and a new line
    monkeypatch.setattr(settings, "cloudflare_turn_key_token", '"secret456secret456"\r\n')  # pasted twice in a row
    monkeypatch.setattr(turn.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setitem(turn._cache, "servers", None)
    sid = ask(client, manager_lhr, target(client, admin)).json()["id"]
    live = client.post(f"{V}/{sid}/accept", headers=employee).json()
    assert live["relay"] is True
    relay = live["ice_servers"][1]
    assert relay["username"] == "u1" and relay["credential"] == "c1" and relay["urls"][0].startswith("turn:")
    client.get(f"{V}/{sid}", headers=manager_lhr)
    assert len(calls) == 1  # cached, not asked again on every poll
    assert calls[0] == ("https://rtc.live.cloudflare.com/v1/turn/keys/key123/credentials/generate-ice-servers", "Bearer secret456")


def test_cloudflare_failure_falls_back_to_stun(monkeypatch):
    import urllib.error

    from app.core.config import settings
    from app.services import turn

    def broken(request, timeout):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(settings, "cloudflare_turn_key_id", "key123")
    monkeypatch.setattr(settings, "cloudflare_turn_key_token", "secret456")
    monkeypatch.setattr(turn.urllib.request, "urlopen", broken)
    monkeypatch.setitem(turn._cache, "servers", None)
    servers = turn.ice_servers()
    assert servers and all(u.startswith("stun:") for s in servers for u in s["urls"])


def test_any_cloudflare_problem_falls_back_to_stun(monkeypatch):
    import http.client

    from app.core.config import settings
    from app.services import turn

    def bad_url(request, timeout):
        raise http.client.InvalidURL("control characters")

    monkeypatch.setattr(settings, "cloudflare_turn_key_id", "key123")
    monkeypatch.setattr(settings, "cloudflare_turn_key_token", "secret456")
    monkeypatch.setattr(turn.urllib.request, "urlopen", bad_url)
    monkeypatch.setitem(turn._cache, "servers", None)
    assert all(u.startswith("stun:") for s in turn.ice_servers() for u in s["urls"])


def test_signal_lock_is_valid_on_postgres():
    # Postgres refuses FOR UPDATE on outer-joined rows; the lock must touch only view_sessions (SQLite ignores locks)
    import uuid

    from sqlalchemy.dialects import postgresql

    from app.api.routes.view_sessions import lock_query

    sql = str(lock_query(uuid.uuid4()).compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in sql
    assert "JOIN" not in sql.upper()
