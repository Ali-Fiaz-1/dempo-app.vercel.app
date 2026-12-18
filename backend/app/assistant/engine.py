# ruff: noqa: E501
"""Answer a question about DEMPO. Claude writes the answer from the retrieved manual pieces when a key is set; otherwise the guide answers."""

import json
import logging
import re
from datetime import timedelta

import httpx
from sqlalchemy import func, select

from app.assistant import kb
from app.assistant.screens import BY_ROUTE, ROUTES, SCREENS, screens_text
from app.core.config import settings
from app.core.timeutil import utcnow
from app.models import AuditLog, User
from app.schemas.assistant import Action, ChatIn, ChatOut
from app.services import attendance_service as att

log = logging.getLogger("dempo.assistant")
API = "https://api.anthropic.com/v1/messages"
ALWAYS = {"/dashboard", "/profile", "/notifications"}

SYSTEM = """You are the DEMPO help assistant, inside the DEMPO app (Digital Employee Management and Performance Optimization).
You help every kind of user, from people who have never used a computer program to technical administrators.

Rules:
1. Answer ONLY from the MANUAL EXCERPTS and PAGES below. If they do not contain the answer, say you are not sure and name who can help (HR or the Super Admin). Never invent a button, page, number or rule.
2. Reply in the language the user writes in (English, Urdu, or Roman Urdu).
3. Level "simple": short sentences, no technical words, numbered steps, say exactly which page and which button. Level "detailed": give the steps, the reason behind each rule, limits and what to do when it fails.
4. If the feature belongs to another role (see "Who sees it"), say so kindly and say who to ask. The user's role and visible pages are given.
5. Never ask for or repeat passwords, codes or tokens. Never give legal, medical or financial advice; the salary figure is an estimate, not a payslip.
6. You can offer actions. The user always confirms them, nothing happens by itself. Offer an action only when the user asked for it or it clearly helps:
   - navigate: open a page. Use only a route from the visible pages.
   - apply_leave: fill a leave request (leave_type annual|sick|casual, start_date, end_date as YYYY-MM-DD, reason). Work out dates from today's date. If type or dates are unclear, ask a question instead.
   - check_in / check_out: for "check me in/out".
   - mark_notifications_read: for "mark all my notifications read".
Reply with ONE JSON object and nothing else: {"answer": "text for the user (plain text, short lines, no markdown tables)", "actions": [{"type": "...", "label": "button text", ...}]}. Use "actions": [] when none."""


def _clean(text: str) -> str:
    text = re.sub(r"\*+|`", "", text)
    text = re.sub(r"^\s*[-•]\s+", "", text.strip())
    text = re.sub(r"\s*\n\s+", " ", text)
    text = re.sub(r"^\|\s*", "", text.strip())
    text = re.sub(r"\s*\|\s*", ": ", text, count=1).rstrip(" |")
    return text.strip()


def used_this_hour(db, user: User) -> int:
    since = utcnow() - timedelta(hours=1)
    return db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.user_id == user.id, AuditLog.action == "assistant_question", AuditLog.created_at > since)) or 0


def mode() -> str:
    return "claude" if settings.anthropic_api_key else "guide"


def _allowed_routes(body: ChatIn) -> set[str]:
    visible = {r for r in body.visible_routes if r in ROUTES}
    return (visible | ALWAYS) if visible else set(ROUTES)


def clean_actions(raw: list, body: ChatIn) -> list[Action]:
    """Only well-formed, allowed actions get through, whatever the model wrote."""
    out: list[Action] = []
    allowed = _allowed_routes(body)
    for item in raw[:3]:
        try:
            action = Action.model_validate(item)
        except Exception:  # noqa: BLE001 - a bad action from the model is simply dropped
            continue
        if action.type == "navigate" and action.route not in allowed:
            continue
        if action.type == "apply_leave" and not (action.leave_type and action.start_date and action.end_date and action.end_date >= action.start_date):
            continue
        if action.type != "navigate":
            action.route = None
        out.append(action)
    return out


# ---------------------------------------------------------------- the built-in guide (no key)
COMMANDS = (
    (re.compile(r"\b(check me in|check in now|mark me present|clock me in)\b", re.I), Action(type="check_in", label="Check me in now")),
    (re.compile(r"\b(check me out|check out now|clock me out)\b", re.I), Action(type="check_out", label="Check me out now")),
    (re.compile(r"\b(mark|set)\b.*\b(notification|alert)s?\b.*\b(read|seen)\b|\bread all notifications\b", re.I), Action(type="mark_notifications_read", label="Mark all my notifications as read")),
)
OPEN = re.compile(r"\b(open|go to|take me|show me|where is|where do i find|where can i find|navigate)\b", re.I)


def guide_answer(body: ChatIn, admin: bool, role: str | None = None) -> ChatOut:
    actions: list[Action] = [a.model_copy() for rx, a in COMMANDS if rx.search(body.message)]
    commands = list(actions)
    allowed = _allowed_routes(body)
    scored = kb.search_scored(body.message, admin=admin, limit=6, role=role)
    best = scored[0][1] if scored else 0.0
    found = [c for c, s in scored if s >= best * 0.5]
    pages = [BY_ROUTE[c.text.split("(")[1].split(")")[0]] for c in found if c.source == "screens" and "(" in c.text]
    asks_open = bool(OPEN.search(body.message))
    for s in pages[:2]:
        if s.route in allowed and (asks_open or len(actions) == 0) and s.route != body.current_route:
            actions.append(Action(type="navigate", label=f"Open {s.label}", route=s.route))
    text_chunks = [c for c in found if c.source != "screens"][: 3 if body.level == "detailed" else 2]
    if commands:
        text_chunks, actions = [], actions[: len(commands)]  # a plain command: no long explanation, just the confirm button
    if actions and not text_chunks:
        answer = "Sure. Please confirm with the button below."
    elif text_chunks:
        lead = "Here is what the DEMPO guide says:" if body.level == "detailed" else "This is what I found in the guide:"
        answer = lead + "\n\n" + "\n\n".join(f"{c.title.split(' > ')[0]}: {_clean(c.text)}" for c in text_chunks)
    elif pages:
        s = pages[0]
        answer = f"{s.label}: {s.what} Who sees it: {s.who}."
    else:
        answer = ("I could not find that in the guide. Try other words, for example: leave, check in, salary, tasks, face, reports. "
                  "If you still need help, ask your HR or the Super Admin.")
    return ChatOut(answer=answer[:3500], actions=actions[:3], mode="guide", suggestions=starters(body))


def starters(body: ChatIn) -> list[str]:
    return ["How do I check in?", "How do I request leave?", "Where is my salary shown?", "What does my score mean?"]


# ---------------------------------------------------------------- Claude
def claude_answer(db, user: User, body: ChatIn, admin: bool, role: str | None = None) -> ChatOut | None:
    chunks = kb.search(body.message + " " + " ".join(t.text for t in body.history[-2:] if t.role == "user"), admin=admin, limit=8)  # all roles: Claude is told the user's role and explains who can do what
    excerpts = "\n\n".join(f"[{c.title}]\n{c.text}" for c in chunks if c.source != "screens") or "(nothing found)"
    visible = _allowed_routes(body)
    pages = "\n".join(line for line in screens_text().splitlines() if line.split(" ")[1] in visible)
    system = (
        f"{SYSTEM}\n\nUser's role: {user.role.name if user.role else 'unknown'}\nLevel: {body.level}\nToday: {att.today_local().isoformat()}\n"
        f"Current page: {body.current_route or 'unknown'}\n\nVISIBLE PAGES (the only routes you may navigate to):\n{pages}\n\nMANUAL EXCERPTS:\n{excerpts}"
    )
    messages = [{"role": t.role, "content": t.text} for t in body.history[-6:]] + [{"role": "user", "content": body.message}]
    while messages and messages[0]["role"] != "user":
        messages.pop(0)
    try:
        response = httpx.post(
            API, timeout=24,
            headers={"x-api-key": settings.anthropic_api_key or "", "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": settings.assistant_model, "max_tokens": 900, "system": system, "messages": messages},
        )
        response.raise_for_status()
        text = "".join(part.get("text", "") for part in response.json().get("content", []) if part.get("type") == "text").strip()
    except (httpx.HTTPError, ValueError) as error:
        log.warning("Claude call failed: %s", type(error).__name__)  # never log the key or the question
        return None
    answer, raw_actions = text, []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            answer, raw_actions = str(data.get("answer", "")).strip() or text, data.get("actions") or []
        except ValueError:
            pass
    return ChatOut(answer=answer[:3500], actions=clean_actions(raw_actions if isinstance(raw_actions, list) else [], body), mode="claude", suggestions=starters(body))


def respond(db, user: User, body: ChatIn) -> ChatOut:
    role = user.role.key if user.role else None
    admin = role in ("super_admin", "hr_manager")
    if settings.anthropic_api_key:
        out = claude_answer(db, user, body, admin, role)
        if out is not None:
            return out
        out = guide_answer(body, admin, role)
        out.answer = "(The smart assistant is busy, so this answer comes from the built-in guide.)\n\n" + out.answer
        return out
    return guide_answer(body, admin, role)


__all__ = ["respond", "mode", "used_this_hour", "SCREENS"]
