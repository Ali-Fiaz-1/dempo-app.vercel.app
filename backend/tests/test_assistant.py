"""Help assistant: finds answers in the manuals, shows only what the role may see, validates actions, limits questions, works with and without a key."""

import httpx
import pytest

from app.assistant import engine, kb
from app.core.config import settings
from app.schemas.assistant import ChatIn
from tests.helpers import API


def ask(client, headers, message, **extra):
    return client.post(f"{API}/assistant/chat", json={"message": message, **extra}, headers=headers)


def test_the_manuals_are_searchable():
    top = kb.search("how do I request leave", admin=False, limit=3)
    assert top and any("leave" in c.text.lower() for c in top)
    assert kb.search("how do I check in with my face", admin=False)[0].text
    assert not kb.search("", admin=False)


def test_admin_guide_is_not_shown_to_plain_employees():
    employee_hits = kb.search("AI_SERVICE_TOKEN server environment", admin=False, limit=10)
    admin_hits = kb.search("AI_SERVICE_TOKEN server environment", admin=True, limit=10)
    assert all(c.source != "admin-guide" for c in employee_hits)
    assert any(c.source == "admin-guide" for c in admin_hits)


def test_guide_answers_and_offers_to_open_the_page(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    out = ask(client, employee, "where do I find my salary").json()
    assert out["mode"] == "guide" and "Wallet" in out["answer"] or any(a["route"] == "/wallet" for a in out["actions"])
    assert any(a["type"] == "navigate" and a["route"] == "/wallet" for a in out["actions"])
    assert out["suggestions"]


def test_guide_commands(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    reply = ask(client, employee, "please check me in").json()
    assert [a["type"] for a in reply["actions"]] == ["check_in"] and len(reply["answer"]) < 80  # a command gets a short answer, not the whole manual
    assert [a["type"] for a in ask(client, employee, "check me out").json()["actions"]] == ["check_out"]
    assert "mark_notifications_read" in [a["type"] for a in ask(client, employee, "mark all my notifications as read").json()["actions"]]


def test_navigation_is_limited_to_the_pages_the_person_has(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    out = ask(client, employee, "open the audit log", visible_routes=["/dashboard", "/leave", "/wallet"]).json()
    assert all(a["route"] != "/audit" for a in out["actions"])


def test_unknown_question_gets_an_honest_answer(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    out = ask(client, employee, "zxqv blorp wibble").json()
    assert "could not find" in out["answer"] and out["actions"] == []


def test_bad_input_and_login_needed(client, employee):
    assert client.post(f"{API}/assistant/chat", json={"message": "hi"}).status_code == 401
    assert ask(client, employee, "").status_code == 422
    assert ask(client, employee, "x" * 1001).status_code == 422


def test_questions_per_hour_are_limited_and_text_is_not_stored(client, employee, admin, db_session, monkeypatch):
    from app.models import AuditLog

    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "assistant_per_hour", 2)
    assert ask(client, employee, "secret question about leave").status_code == 200
    assert ask(client, employee, "another").status_code == 200
    assert ask(client, employee, "third").status_code == 429
    assert ask(client, admin, "first one of the admin").status_code == 200  # the limit is per person
    status_ = client.get(f"{API}/assistant/status", headers=employee).json()
    assert status_ == {"mode": "guide", "per_hour": 2, "used_this_hour": 2}
    with db_session() as db:
        for row in db.query(AuditLog).filter(AuditLog.action == "assistant_question"):
            assert "secret" not in str(row.details)


def mock_claude(monkeypatch, text=None, fail=False):
    seen = {}

    def post(url, **kw):
        seen["url"], seen["kw"] = url, kw
        if fail:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(engine.httpx, "post", post)
    return seen


def test_claude_answer_with_confirmed_style_actions(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    reply = ('{"answer": "I filled the leave form.", "actions": [{"type": "apply_leave", "label": "Apply leave", "leave_type": "sick",'
             ' "start_date": "2026-12-21", "end_date": "2026-12-22", "reason": "Fever"},'
             ' {"type": "navigate", "label": "Open audit", "route": "/audit"},'
             ' {"type": "apply_leave", "label": "bad", "leave_type": "sick"},'
             ' {"type": "delete_everything", "label": "evil"}]}')
    seen = mock_claude(monkeypatch, reply)
    out = ask(client, employee, "I am sick, take leave on 21 and 22 December", visible_routes=["/leave", "/dashboard"]).json()
    assert out["mode"] == "claude" and out["answer"] == "I filled the leave form."
    assert [a["type"] for a in out["actions"]] == ["apply_leave"]  # audit page not visible, incomplete and unknown actions dropped
    sent = seen["kw"]
    assert sent["headers"]["x-api-key"] == "sk-test" and "MANUAL EXCERPTS" in sent["json"]["system"]
    assert "@" not in sent["json"]["system"] and sent["json"]["messages"][-1]["content"].startswith("I am sick")


def test_claude_plain_text_reply_still_works_and_failure_falls_back(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    mock_claude(monkeypatch, "Just open the Leave page.")
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "claude" and out["answer"] == "Just open the Leave page." and out["actions"] == []
    mock_claude(monkeypatch, fail=True)
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "guide" and "built-in guide" in out["answer"]


def test_history_must_start_with_the_user(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    seen = mock_claude(monkeypatch, '{"answer":"ok","actions":[]}')
    user = type("U", (), {"role": type("R", (), {"name": "Employee", "key": "employee"})()})()
    body = ChatIn(message="and then?", history=[{"role": "assistant", "text": "Hello"}, {"role": "user", "text": "leave?"}, {"role": "assistant", "text": "Open Leave."}])
    engine.respond(None, user, body)
    assert [m["role"] for m in seen["kw"]["json"]["messages"]] == ["user", "assistant", "user"]


def test_knowledge_copy_matches_the_manuals():
    from pathlib import Path

    docs = Path(__file__).resolve().parents[2] / "docs"
    if not docs.exists():
        pytest.skip("docs folder not present")
    for name in ("USER-MANUAL", "ADMIN-GUIDE"):
        assert (docs / f"{name}.md").read_text(encoding="utf-8") == (kb.KB_DIR / f"{name.lower().replace('user-manual', 'user-manual').replace('admin-guide', 'admin-guide')}.md").read_text(encoding="utf-8"), (
            f"Copy docs/{name}.md to backend/app/assistant/kb/ again"
        )
