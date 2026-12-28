"""Small helpers shared by the Phase 2 tests."""

import re

from app.services import email as mail

API = "/api/v1"


def last_token() -> str:
    """The token in the link of the most recent email."""
    return re.search(r"token=([\w-]+)", mail.outbox[-1]["body"]).group(1)


def branch_id(client, headers, code: str) -> str:
    return next(b["id"] for b in client.get(f"{API}/branches", headers=headers).json() if b["code"] == code)


def find_employee(client, headers, email: str) -> dict:
    page = client.get(f"{API}/employees?search={email}&page_size=50", headers=headers).json()
    return next(e for e in page["items"] if e["email"] == email)


def find_user(client, headers, email: str) -> dict:
    page = client.get(f"{API}/users?search={email}", headers=headers).json()
    return next(u for u in page["items"] if u["email"] == email)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def activate(client, email: str, temporary_password: str, new_password: str, token: str | None = None):
    """Finish an account's activation link like the person would: details, authenticator key, first code, own password."""
    from app.services import mfa_service

    token = token or last_token()
    started = client.post(f"{API}/auth/activate/start", json={"token": token, "email": email, "temporary_password": temporary_password})
    assert started.status_code == 200, started.text
    code = mfa_service.code_at(started.json()["secret"], mfa_service.current_step())
    return client.post(
        f"{API}/auth/activate/complete",
        json={"token": token, "email": email, "temporary_password": temporary_password, "new_password": new_password, "code": code},
    )
