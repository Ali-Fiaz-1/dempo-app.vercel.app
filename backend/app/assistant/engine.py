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
5. Never write page addresses such as /leave or /audit; use the page names. Never ask for or repeat passwords, codes or tokens. Never give legal, medical or financial advice; the salary figure is an estimate, not a payslip.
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
    """Which engine answers: claude, gemini (free) or the built-in guide."""
    wanted = settings.assistant_provider.lower()
    if wanted == "guide":
        return "guide"
    if wanted in ("auto", "claude") and settings.anthropic_api_key:
        return "claude"
    if wanted in ("auto", "gemini") and settings.gemini_api_key:
        return "gemini"
    return "guide"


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
MANAGER_TASK = re.compile(r"\b(approve|reject|acknowledge|assign|deactivate|reactivate|delete|erase|import|configure|set up|setup|create (a )?(user|account|task|branch|role)|add (a |an |new )?(employee|camera|zone|user|branch|shift|holiday)|change (the )?(role|permission|setting)|reset (a |the )?face|turn off two)\b", re.I)
OPEN = re.compile(r"\b(open|go to|take me|show me|where is|where do i find|where can i find|navigate)\b", re.I)


ROLE_LABEL = {"employee": "Employee", "branch_manager": "Branch Manager", "hr_manager": "HR Manager", "super_admin": "Super Admin"}
HERE = re.compile(r"\b(this page|this screen|this section|current page|what is this|where am i)\b|\b(explain|guide|help)\b.*\b(here|page|screen)\b|\bwhat can i do here\b", re.I)
WHAT_CAN_I = re.compile(r"\bwhat (can|do) (i|you) (do|have)|\bwhat are my (features|duties|tasks|options)\b|\bwhat can you do\b|\bguide me\b|\bgive me a tour\b|\bwhere do i start\b|\bwhat features\b|\bwhat should i do\b|\bshow me everything\b", re.I)


def _bullets(text: str) -> str:
    return "\n".join("• " + re.sub(r"^\s*(?:[-•]|\d+[.)])\s*", "", line) if re.match(r"\s*(?:[-•]|\d+[.)])\s+", line) else line for line in text.splitlines())


def _block(title: str, text: str) -> str:
    return f"{title}:\n{_bullets(text)}"


def page_overview(body: ChatIn, role_label: str, role: str | None) -> ChatOut | None:
    """What the page the person is on is for, and exactly what their role does there."""
    route = body.current_route
    chunks = [c for c in kb.load()[0] if c.source == "guide" and c.route == route]
    if not chunks or route not in BY_ROUTE:
        return None
    page = BY_ROUTE[route].label
    purpose = [c.text for c in chunks if c.part == "purpose"]
    own = [c.text for c in chunks if c.part == role_label] or [c.text for c in chunks if c.part == "Employee"]
    tips = [c.text for c in chunks if c.part == "tips"]
    parts = [f"{page}: {purpose[0]}" if purpose else page, _block(f"As {role_label} you can", "\n".join(own[:2] if body.level == "detailed" else own[:1]))]
    if body.level == "detailed" and tips:
        parts.append(_block("Common problems", tips[0]))
    return ChatOut(answer="\n\n".join(parts)[:3500], actions=[], mode="guide", suggestions=starters(body))


def role_overview(body: ChatIn, role_label: str) -> ChatOut:
    chunks = [c for c in kb.load()[0] if c.source == "guide" and c.route == "/roles" and c.part == role_label]
    names = [BY_ROUTE[r].label for r in body.visible_routes if r in BY_ROUTE]
    parts = [_block(f"As {role_label}, this is what DEMPO lets you do", "\n".join(c.text for c in chunks))] if chunks else []
    if names:
        parts.append("Pages in your menu: " + ", ".join(names) + ".\nAsk me about any of them, for example: What can I do in Leave?")
    return ChatOut(answer="\n\n".join(parts)[:3500] or "Ask me about any page of DEMPO.", actions=[], mode="guide", suggestions=starters(body))


SMALL_TALK = [
    (re.compile(r"^\s*(salam|assalam|aoa|slam)", re.I), "Wa Alaikum Assalam! I am the DEMPO assistant. Tell me what you want to do and I will guide you step by step."),
    (re.compile(r"^\s*(hi|hello|hey|hii+|salam|assalam[\w\s-]*|aoa|good (morning|afternoon|evening))\b[\s!.,]*$", re.I),
     "Hello! I am the DEMPO assistant. I can explain any page, tell you what your role can do, or open a page for you. What would you like to do?"),
    (re.compile(r"\b(thank|thanks|thx|shukriya|jazak)", re.I), "You are welcome! Ask me anything else about DEMPO, any time."),
    (re.compile(r"\bhow are you\b|\bkaise ho\b|\bkya haal\b", re.I), "I am doing well, thank you for asking. How can I help you in DEMPO today?"),
    (re.compile(r"\bwho are you\b|\byour name\b|\bwhat are you\b", re.I),
     "I am the DEMPO assistant, a helper built into this app. I know every page and what each role does there. Ask me, for example: How do I request leave?"),
    (re.compile(r"^\s*(bye|goodbye|good night|see you|allah hafiz|khuda hafiz)\b", re.I), "Goodbye! I am here whenever you need help."),
]
HOW = re.compile(r"\bhow\b|\bsteps?\b|\bcan i\b|\bwhere\b|\bwhat do i do\b|\bkaise\b|\bkese\b|کیسے", re.I)


def _title(c) -> str:
    page = c.title.split(" > ")[0]
    if c.source != "guide":
        return page
    if c.part in kb.ROLES:
        return f"On the {page} page, as {c.part}"
    return f"About {page}" if c.part == "purpose" else f"Common problems on {page}" if c.part == "tips" else page


def rank(body: ChatIn, admin: bool, role: str | None) -> list:
    """Matching guide pieces, best first. Pages the person cannot open count less; the page they are on counts more."""
    allowed = _allowed_routes(body)
    scored = kb.search_scored(body.message, admin=admin, limit=8, role=role)
    if allowed:
        scored = sorted(
            ((c, sc * (0.55 if c.source == "guide" and c.route not in allowed and c.route != "/roles" else 1.25 if c.route and c.route == body.current_route else 1.0)) for c, sc in scored),
            key=lambda x: -x[1],
        )
    return scored


def guide_answer(body: ChatIn, admin: bool, role: str | None = None) -> ChatOut:
    role_label = ROLE_LABEL.get(role or "", "Employee")
    actions: list[Action] = [a.model_copy() for rx, a in COMMANDS if rx.search(body.message)]
    commands = list(actions)
    if not commands:
        for rx, reply in SMALL_TALK:
            if rx.search(body.message):
                return ChatOut(answer=reply, actions=[], mode="guide", suggestions=starters(body))
        if HERE.search(body.message):
            out = page_overview(body, role_label, role)
            if out:
                return out
        if WHAT_CAN_I.search(body.message):
            return role_overview(body, role_label)
    allowed = _allowed_routes(body)
    scored = rank(body, admin, role)
    best = scored[0][1] if scored else 0.0
    found = [c for c, s in scored if s >= best * 0.5]
    # A better answer exists but is written for a higher role: say who does it instead of hiding it.
    note = ""
    if MANAGER_TASK.search(body.message):
        for c, sc in kb.search_scored(body.message, admin=True, limit=6):
            if c.role and not kb.role_allowed(c.role, role) and sc >= best * 0.5:
                note = f"This is done by a {c.role}. Your role is {role_label}, so please ask your {c.role}.\n\n"
                break
    pages = [BY_ROUTE[c.text.split("(")[1].split(")")[0]] for c in found if c.source == "screens" and "(" in c.text]
    for c in found:
        if c.source == "guide" and c.route in BY_ROUTE and BY_ROUTE[c.route] not in pages:
            pages.append(BY_ROUTE[c.route])
    asks_open = bool(OPEN.search(body.message))
    for s in pages[:2]:
        if s.route in allowed and (asks_open or len(actions) == 0) and s.route != body.current_route:
            actions.append(Action(type="navigate", label=f"Open {s.label}", route=s.route))
    text_chunks = [c for c in found if c.source != "screens"]
    if any(c.source == "guide" for c in text_chunks):
        text_chunks = [c for c in text_chunks if c.source == "guide"]  # the page guide is the better answer; do not repeat the older manual text beside it
    how = bool(HOW.search(body.message))

    def order(c) -> int:  # "how do I" wants my role's steps first; "what is" wants the purpose first; tips and other roles come last
        if c.part == role_label:
            return 0 if how else 1
        if c.part == "purpose":
            return 1 if how else 0
        return 4 if c.part == "tips" else 3 if c.part in kb.ROLES else 2

    text_chunks.sort(key=order)
    text_chunks = text_chunks[:3] if body.level == "detailed" else text_chunks[:1]  # Short: the single best block
    if commands:
        text_chunks, actions = [], actions[: len(commands)]  # a plain command: no long explanation, just the confirm button
    if actions and not text_chunks and not note:
        answer = "Sure. Please confirm with the button below."
    elif text_chunks or note:
        def body_of(c) -> str:
            text = c.text if body.level == "detailed" else "\n".join(c.text.splitlines()[:3])  # Short: the first three points only
            return text

        shown = "\n\n".join(_block(_title(c), body_of(c)) if c.source == "guide" else f"{c.title.split(' > ')[0]}: {_clean(c.text)}" for c in text_chunks)
        if body.level != "detailed" and any(len(c.text.splitlines()) > 3 for c in text_chunks):
            shown += "\n\nThat is the short version. Switch to Detailed for every step."
        answer = note + shown
    elif pages:
        s = pages[0]
        answer = f"{s.label}: {s.what} Who sees it: {s.who}."
    else:
        answer = ("I could not find that in the guide. Could you say it in other words? For example: leave, check in, salary, tasks, face, reports. "
                  "Or ask me: What can I do here? If you still need help, ask your HR or the Super Admin.")
    return ChatOut(answer=answer[:3500], actions=actions[:3], mode="guide", suggestions=starters(body))


def starters(body: ChatIn) -> list[str]:
    return ["What can I do here?", "What can I do in DEMPO?", "How do I request leave?", "How do I check in?"]


# ---------------------------------------------------------------- the language model (Claude or Gemini)
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def call_model(engine_name: str, system: str, messages: list[dict]) -> str | None:
    """The model's text, or None when it cannot be reached (the guide then answers). Keys and questions are never logged."""
    try:
        if engine_name == "claude":
            response = httpx.post(
                API, timeout=24,
                headers={"x-api-key": settings.anthropic_api_key or "", "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": settings.assistant_model, "max_tokens": 900, "system": system, "messages": messages},
            )
            response.raise_for_status()
            return "".join(part.get("text", "") for part in response.json().get("content", []) if part.get("type") == "text").strip()
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages],
            # Gemini counts its thinking in this limit, so a small one cuts the answer off.
            "generationConfig": {"maxOutputTokens": 4000, "temperature": 0.2, "responseMimeType": "application/json"},
        }
        models = list(dict.fromkeys(m for m in (settings.assistant_gemini_model, settings.assistant_gemini_fallback_model) if m))
        for number, model in enumerate(models, 1):
            try:
                response = httpx.post(GEMINI.format(model=model), timeout=15, headers={"x-goog-api-key": settings.gemini_api_key or "", "content-type": "application/json"}, json=payload)
                response.raise_for_status()
                break
            except httpx.HTTPError as error:
                busy = not isinstance(error, httpx.HTTPStatusError) or error.response.status_code in (429, 500, 502, 503, 504)
                if not busy or number == len(models):
                    raise
                log.warning("gemini model %s is busy, trying the next one", model)
        parts = response.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
        log.warning("%s call failed: %s", engine_name, type(error).__name__)
        return None
def model_answer(engine_name: str, user: User, body: ChatIn, admin: bool, role: str | None = None) -> ChatOut | None:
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
    text = call_model(engine_name, system, messages)
    if text is None:
        return None
    answer, raw_actions = text, []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            answer, raw_actions = str(data.get("answer", "")).strip() or text, data.get("actions") or []
        except ValueError:
            pass
    # Page addresses are for the buttons, not for people to read.
    answer = re.sub(r"\s*\((?:/[a-z-]+)\)|\s*Page: /[a-z-]+", "", answer).strip()
    if answer.lstrip().startswith(("{", "```")):
        return None  # a cut-off or wrapped reply: better the guide's answer than raw code on the screen
    return ChatOut(answer=answer[:3500], actions=clean_actions(raw_actions if isinstance(raw_actions, list) else [], body), mode=engine_name, suggestions=starters(body))


def respond(db, user: User, body: ChatIn) -> ChatOut:
    role = user.role.key if user.role else None
    admin = role in ("super_admin", "hr_manager")
    engine_name = mode()
    if engine_name != "guide":
        out = model_answer(engine_name, user, body, admin, role)
        if out is not None:
            return out
        out = guide_answer(body, admin, role)
        out.answer = "(The smart assistant is busy, so this answer comes from the built-in guide.)\n\n" + out.answer
        return out
    return guide_answer(body, admin, role)


__all__ = ["respond", "mode", "used_this_hour", "SCREENS"]
