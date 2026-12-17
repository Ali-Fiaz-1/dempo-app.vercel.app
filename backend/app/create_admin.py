"""Create a Super Admin from the server's command line. Needed once on a new system, where no account exists yet.

Run: python -m app.create_admin --email you@company.com --name "Your Name"

The password is asked for (not shown, not kept in the shell history). For scripts, set ADMIN_PASSWORD instead.
Also creates the four standard roles when they are missing. No demo data is added.
"""

import argparse
import getpass
import os
import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.permissions import RoleKey
from app.core.security import PASSWORD_RULE_TEXT, hash_password, is_strong_password
from app.models import User
from app.seed import ensure_roles
from app.services import audit


class AdminError(Exception):
    """A problem the person at the keyboard can fix."""


def create_admin(db: Session, email: str, name: str, password: str) -> User:
    try:
        email = validate_email(email.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise AdminError(f"Not a valid email address: {exc}") from exc
    if not name.strip():
        raise AdminError("The name is empty.")
    if not is_strong_password(password):
        raise AdminError(PASSWORD_RULE_TEXT)
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise AdminError("An account with this email already exists. Nothing was changed.")
    role = ensure_roles(db)[RoleKey.SUPER_ADMIN]
    user = User(email=email, full_name=name.strip(), password_hash=hash_password(password), role_id=role.id)
    db.add(user)
    db.flush()
    audit.record(db, "user_created", actor_email="command line", entity="user", entity_id=user.id, details={"role": "super_admin"})
    db.commit()
    return user


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a Super Admin")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Repeat the password: ") != password:
            print("The passwords are not the same.", file=sys.stderr)
            return 1
    try:
        with SessionLocal() as db:
            user = create_admin(db, args.email, args.name, password)
            print(f"Super Admin created: {user.email}. You can sign in now.")
    except AdminError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
