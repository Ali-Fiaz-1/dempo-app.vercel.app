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
    out = ask(client, employee, "open the activity history", visible_routes=["/dashboard", "/leave", "/wallet"]).json()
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


def test_free_gemini_engine_is_used_when_only_its_key_is_set(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "gemini_api_key", "g-test")
    seen = {}

    def post(url, **kw):
        seen["url"], seen["kw"] = url, kw
        body = {"candidates": [{"content": {"parts": [{"text": '{"answer": "Open Leave.", "actions": [{"type": "navigate", "label": "Open Leave", "route": "/leave"}]}'}]}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(engine.httpx, "post", post)
    assert client.get(f"{API}/assistant/status", headers=employee).json()["mode"] == "gemini"
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "gemini" and out["answer"] == "Open Leave." and out["actions"][0]["route"] == "/leave"
    assert "generativelanguage.googleapis.com" in seen["url"] and seen["kw"]["headers"]["x-goog-api-key"] == "g-test"
    assert seen["kw"]["json"]["contents"][-1] == {"role": "user", "parts": [{"text": "how do I request leave"}]}
    assert "MANUAL EXCERPTS" in seen["kw"]["json"]["systemInstruction"]["parts"][0]["text"]
    # Claude wins when both keys are set, and the provider can be forced
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    assert engine.mode() == "claude"
    monkeypatch.setattr(settings, "assistant_provider", "gemini")
    assert engine.mode() == "gemini"
    monkeypatch.setattr(settings, "assistant_provider", "guide")
    assert engine.mode() == "guide"


def test_gemini_failure_or_odd_reply_falls_back_to_the_guide(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "gemini_api_key", "g-test")
    monkeypatch.setattr(engine.httpx, "post", lambda url, **kw: httpx.Response(200, json={"candidates": []}, request=httpx.Request("POST", url)))
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "guide" and "built-in guide" in out["answer"]


# ---------------------------------------------------------------- the per-page, per-role guides
def guide(message, role, route=None, level="simple", routes=None):
    return engine.guide_answer(ChatIn(message=message, current_route=route, level=level, visible_routes=routes or []), role in ("hr_manager", "super_admin"), role)


def test_every_page_has_a_guide_with_all_four_roles():
    from app.assistant.screens import SCREENS

    chunks = kb.load()[0]
    for screen in SCREENS:
        parts = {c.part for c in chunks if c.source == "guide" and c.route == screen.route}
        assert {"purpose", "Employee", "Branch Manager", "HR Manager", "Super Admin", "tips"} <= parts, f"{screen.route} guide is incomplete: {parts}"


def test_what_can_i_do_here_uses_the_page_and_the_role():
    employee = guide("what can I do here", "employee", "/leave").answer
    manager = guide("what can I do here", "branch_manager", "/leave").answer
    assert "As Employee you can" in employee and "Request leave" in employee
    assert "As Branch Manager you can" in manager and "Approve" in manager and employee != manager


def test_what_can_i_do_in_dempo_lists_the_role_and_menu():
    out = guide("what can I do in DEMPO", "hr_manager", routes=["/dashboard", "/employees", "/leave"]).answer
    assert "HR Manager" in out and "Employees" in out and "Live board" in out  # HR is told it has no live board


def test_an_employee_asking_for_a_manager_task_is_told_who_does_it():
    out = guide("how do I approve a leave request", "employee").answer
    assert "ask your Branch Manager" in out or "ask your HR Manager" in out
    assert "ask your" not in guide("how do I approve a leave request", "branch_manager").answer


def test_super_admin_sees_camera_steps_but_employee_does_not_get_them_as_their_own():
    assert "Add camera" in guide("how do I add a camera", "super_admin").answer
    assert "Super Admin" in guide("how do I add a camera", "employee").answer  # pointed to the Super Admin


def test_manual_has_no_attachment_claim_the_app_cannot_do():
    from pathlib import Path

    assert "attach a file" not in (Path(kb.KB_DIR) / "user-manual.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- accuracy: a real question gets the right page first
QUESTIONS = [
("how do I request leave","employee","/leave"),("I want a day off","employee","/leave"),("how many leave days do I have left","employee","/leave"),
("how do I approve leave","branch_manager","/leave"),("cancel my leave request","employee","/leave"),
("how do I check in","employee","/attendance"),("I forgot to check out","employee","/attendance"),("fix my attendance mistake","employee","/attendance"),
("what is my salary","employee","/wallet"),("how do I change my password","employee","/profile"),("set up two step login","employee","/profile"),
("how do I add a new employee","hr_manager","/employees"),("import employees from a file","hr_manager","/employees"),("deactivate an employee","hr_manager","/employees"),
("register my face","employee","/faces"),("face check in is not working","employee","/faces"),("reset an employee's face","hr_manager","/faces"),
("how do I create a task","branch_manager","/tasks"),("move a task to done","employee","/tasks"),
("what does my score mean","employee","/scores"),("how is the score calculated","super_admin","/scores"),
("how do I add a camera","super_admin","/cameras"),("draw a zone on the camera","super_admin","/cameras"),
("who is working right now","branch_manager","/live"),("watch an employee's screen","branch_manager","/live"),
("what is the office TV","branch_manager","/wall"),("show the check-in desk","branch_manager","/kiosk"),
("how do I post an announcement","hr_manager","/announcements"),("send a message to a colleague","employee","/chat"),
("where is my wallet balance","employee","/wallet"),("play a game","employee","/games"),
("what are alerts","branch_manager","/alerts"),("acknowledge an alert","branch_manager","/alerts"),
("create a new branch","super_admin","/branches"),("add a shift","hr_manager","/shifts"),("add a public holiday","hr_manager","/shifts"),
("export a report","branch_manager","/reports"),("who changed this record","super_admin","/audit"),
("change the scoring rules","super_admin","/settings"),("create a user account","super_admin","/users"),("change what a role can do","super_admin","/roles"),
("what are Suggestions","hr_manager","/suggestions"),("use the my webcam","employee","/webcam"),("how do I read my notifications","employee","/notifications"),
("what is the dashboard","employee","/dashboard"),("I cannot see a page in my menu","employee","/roles"),
]
EMPLOYEE_MENU =['/dashboard','/attendance','/leave','/tasks','/wallet','/chat','/games','/announcements','/webcam','/alerts','/scores','/reports','/notifications','/profile','/faces']
MENUS ={'employee': EMPLOYEE_MENU,'branch_manager':EMPLOYEE_MENU + ['/live','/employees','/branches','/kiosk','/cameras','/wall','/suggestions'],'hr_manager':EMPLOYEE_MENU + ['/employees','/branches','/users','/kiosk','/shifts','/suggestions'],'super_admin':EMPLOYEE_MENU + ['/live','/employees','/branches','/kiosk','/cameras','/wall','/suggestions','/users','/shifts','/settings','/audit']}


def test_everyday_questions_find_the_right_page_for_the_role():
    wrong = []
    for question, role, route in QUESTIONS:
        pieces = engine.rank(ChatIn(message=question, visible_routes=MENUS[role]), role in ("hr_manager", "super_admin"), role)
        first = next((c.route for c, _ in pieces if c.source == "guide"), None)
        if first != route:
            wrong.append((question, role, route, first))
    assert len(wrong) <= 2, wrong  # 46 questions; at most a couple of near misses


def test_short_is_shorter_than_detailed():
    short = guide("how do I request leave", "employee", level="simple").answer
    detailed = guide("how do I request leave", "employee", level="detailed").answer
    assert len(short) < len(detailed) and "Switch to Detailed" in short
    assert short.count("•") <= 3


def test_small_talk_gets_a_friendly_reply():
    assert "DEMPO assistant" in guide("hello", "employee").answer
    assert "welcome" in guide("thanks", "employee").answer.lower()


# ---------------------------------------------------------------- accuracy: the question sets must keep landing on the right page
def test_the_guide_lands_on_the_right_page_for_most_questions():
    from app.assistant import evaluate

    for name, minimum in (("questions.json", 0.9), ("questions_unseen.json", 0.85)):
        evaluate.QUESTIONS = evaluate.Path(evaluate.__file__).with_name(name)
        wrong, _ = evaluate.run(model=False)
        total = len(evaluate.questions())
        assert (total - len(wrong)) / total >= minimum, f"{name}: {wrong}"


def test_urdu_and_roman_urdu_are_understood():
    assert any(c.route == "/leave" for c in kb.search("مجھے چھٹی چاہیے", admin=False))
    assert any(c.route == "/wallet" for c in kb.search("meri tankhwah kahan hai", admin=False))


def test_a_cut_off_model_reply_is_not_shown_as_code(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    mock_claude(monkeypatch, '{"answer": "Open the Leave pa')
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "guide" and "{" not in out["answer"]


def test_a_busy_gemini_model_is_replaced_by_the_lighter_one(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "gemini_api_key", "g-test")
    urls = []

    def post(url, **kw):
        urls.append(url)
        if len(urls) == 1:
            return httpx.Response(503, request=httpx.Request("POST", url))
        body = {"candidates": [{"content": {"parts": [{"text": '{"answer": "Open Leave.", "actions": []}'}]}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(engine.httpx, "post", post)
    out = ask(client, employee, "how do I request leave").json()
    assert out["mode"] == "gemini" and out["answer"] == "Open Leave."
    assert len(urls) == 2 and settings.assistant_gemini_fallback_model in urls[1]


def test_page_addresses_are_removed_from_model_answers(client, employee, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    mock_claude(monkeypatch, '{"answer": "Open the Activity history page (/audit). Page: /tasks", "actions": []}')
    assert ask(client, employee, "history").json()["answer"] == "Open the Activity history page."
