# ruff: noqa: E501
"""Understanding the question: Roman Urdu and Urdu words, and everyday phrases that mean one certain page."""

import re

# Word -> the English words the guides use. Added to the question before searching; the person's own text is not changed.
ROMAN = {
    "chutti": "leave", "chuti": "leave", "chhutti": "leave", "rukhsat": "leave", "bimar": "sick leave", "beemar": "sick leave", "tankhwah": "salary", "tankha": "salary", "tankhwa": "salary", "paisay": "salary", "paise": "salary",
    "hazri": "attendance check in", "haazri": "attendance check in", "kaam": "task", "kam": "task", "mulazim": "employee", "naya": "new add", "nayi": "new add", "badlun": "change", "badalna": "change", "tabdeel": "change", "tabdil": "change",
    "lagani": "check in", "lagao": "check in", "lagaun": "check in", "kahan": "where", "kaise": "how", "kese": "how", "karen": "do", "karun": "do", "dikhao": "show", "dikhega": "see", "hata": "delete", "shamil": "add",
    "paighaam": "message", "tasveer": "photo", "tasweer": "photo", "camra": "camera",
}
URDU = {
    "چھٹی": "leave", "چھٹیاں": "leave", "بیمار": "sick leave", "تنخواہ": "salary", "حاضری": "attendance check in", "کام": "task", "ملازم": "employee", "نیا": "new add", "پاس": "password", "ورڈ": "password",
    "پاسورڈ": "password", "تبدیل": "change", "بدلوں": "change", "کہاں": "where", "کیسے": "how", "کارکردگی": "performance score", "پیغام": "message", "تصویر": "photo", "میٹنگ": "meeting", "کیمرہ": "camera", "رپورٹ": "report",
}

# Everyday phrases whose meaning is one page. The page's own guide is then preferred over pages that only share a word.
INTENTS: tuple[tuple[str, str], ...] = (
    ("/leave", r"\b(sick|ill|leave|chutti|chuti|chhutti|day off|days off|holidays? (do i have|left)|won'?t (be )?(come|coming)|will not come|not coming)\b|چھٹی"),
    ("/attendance", r"\b(check(ed)?[ -]?(in|out)|attendance|late|absent|shift swap|swap (my )?shift|hazri|haazri)\b|حاضری"),
    ("/wallet", r"\b(salary|wallet|my pay|pay less|how much money|tankh\w*)\b|تنخواہ"),
    ("/profile", r"\b(password|two[ -]?step|authenticator|my (photo|phone number|nickname)|register my face)\b|پاس ?ورڈ"),
    ("/scores", r"\b(efficiency|performance|my score|score low|scored?)\b|کارکردگی"),
    ("/users", r"\b(login for|create (a )?login|activation link|access to the app|what (a )?role (is allowed|can))\b|\brole\b.*\b(allowed|permission)"),
    ("/employees", r"\b(new employee|add (an )?employee|import employees|cnic|left the company|resigned|naya mulazim)\b"),
    ("/audit", r"\b(who (deleted|changed|edited|added)|history of changes|activity history)\b"),
    ("/settings", r"\b(scoring weights?|how long .* (kept|stored)|data .* (kept|retention)|(switch|turn) (off|on) (the )?games)\b"),
    ("/live", r"\b(working (right )?now|who is working|employee'?s screen|kaam kar raha)\b"),
    ("/tasks", r"\b(tasks?|work is due|mera kaam)\b"),
    ("/meetings", r"\bmeetings?\b|میٹنگ"),
    ("/shifts", r"\b(office timing|working hours|public holiday|add (a )?holiday)\b"),
)
_INTENTS = tuple((route, re.compile(pattern, re.I)) for route, pattern in INTENTS)


def expand(question: str) -> str:
    """The question plus the English words for any Roman Urdu or Urdu in it."""
    extra = [ROMAN[w] for w in re.findall(r"[a-z]+", question.lower()) if w in ROMAN]
    extra += [english for word, english in URDU.items() if word in question]
    return " ".join([question, *extra])


def intent_routes(question: str) -> set[str]:
    return {route for route, rx in _INTENTS if rx.search(question)}
