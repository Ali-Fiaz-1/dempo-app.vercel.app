# ruff: noqa: E501
"""How accurate is the assistant? Asks every question in questions.json and checks that it lands on the right page.

`python -m app.assistant.evaluate`          the built-in guide (no key needed)
`python -m app.assistant.evaluate --model`  Claude or Gemini, when a key is set (uses one request per question)
"""

import argparse
import json
import time
from pathlib import Path

from app.assistant import engine, kb
from app.assistant.screens import BY_ROUTE
from app.schemas.assistant import ChatIn

QUESTIONS = Path(__file__).with_name("questions.json")


def questions() -> list[list[str]]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def right(out, route: str) -> bool:
    """The answer opens the right page or names it."""
    return any(a.route == route for a in out.actions) or BY_ROUTE[route].label.lower() in out.answer.lower()


def found(role: str, question: str, route: str) -> bool:
    """A model can only answer well if the right page's guide is among the pieces it is given."""
    return any(c.route == route for c in kb.search(question, admin=role in ("hr_manager", "super_admin"), limit=8))


def run(model: bool, pause: float = 0.0) -> tuple[list, list]:
    wrong, missing = [], []
    for role, question, route in questions():
        admin = role in ("hr_manager", "super_admin")
        body = ChatIn(message=question)
        if model:
            user = type("U", (), {"role": type("R", (), {"name": engine.ROLE_LABEL[role], "key": role})()})()
            out = engine.model_answer(engine.mode(), user, body, admin, role)
            time.sleep(pause)
        else:
            out = engine.guide_answer(body, admin, role)
        if out is None or not right(out, route):
            wrong.append((role, question, route, out.answer[:100] if out else "(no reply from the model)"))
        if not found(role, question, route):
            missing.append((role, question, route))
    return wrong, missing


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--model", action="store_true")
    args.add_argument("--pause", type=float, default=5.0, help="seconds between model requests (free keys are limited per minute)")
    options = args.parse_args()
    if options.model and engine.mode() == "guide":
        raise SystemExit("No model key is set. Set GEMINI_API_KEY (or ANTHROPIC_API_KEY) first.")
    bad, lost = run(options.model, options.pause)
    total = len(questions())
    print(f"{engine.mode() if options.model else 'built-in guide'}: right page for {total - len(bad)} of {total} ({100 * (total - len(bad)) // total} %)")
    print(f"right page's guide found by the search: {total - len(lost)} of {total}")
    for role, question, route, answer in bad:
        print(f"WRONG  [{role}] {question!r} -> expected {route}\n       {answer!r}".encode("ascii", "backslashreplace").decode())
    for role, question, route in lost:
        print(f"NOT FOUND  [{role}] {question!r} {route}".encode("ascii", "backslashreplace").decode())
