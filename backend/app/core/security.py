"""Password hashing (Argon2), password rules, JWT tokens and field encryption."""

import base64
import hashlib
import re
import uuid
from datetime import timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.timeutil import utcnow

_hasher = PasswordHasher()

# AUTH-09: at least 8 characters with upper case, lower case and a digit.
PASSWORD_RULE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$")
PASSWORD_RULE_TEXT = "Password must have at least 8 characters, with upper case, lower case and a digit."


def is_strong_password(password: str) -> bool:
    return bool(PASSWORD_RULE.match(password or ""))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


class TokenError(Exception):
    pass


def _encode(claims: dict[str, Any], lifetime: timedelta) -> str:
    now = utcnow()
    payload = {**claims, "iat": now, "exp": now + lifetime}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: uuid.UUID, role_key: str, token_version: int) -> tuple[str, int]:
    lifetime = timedelta(minutes=settings.access_token_minutes)
    token = _encode({"sub": str(user_id), "type": "access", "role": role_key, "ver": token_version}, lifetime)
    return token, int(lifetime.total_seconds())


def create_refresh_token(user_id: uuid.UUID, jti: uuid.UUID, days: int) -> str:
    return _encode({"sub": str(user_id), "type": "refresh", "jti": str(jti)}, timedelta(days=days))


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Session expired") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid token") from exc
    if payload.get("type") != expected_type:
        raise TokenError("Wrong token type")
    return payload


def _fernet() -> Fernet:
    key = settings.encryption_key
    if not key:
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.secret_key.encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt_value(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt_value(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return None
