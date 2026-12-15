"""Part 3.1: face enrolment, liveness challenges, matching and mismatch alerts.

How it works
- The browser finds the face and turns it into a face code (128 numbers, face-api.js style) on the device. The
  server never receives a photo or video, only the numbers.
- A code is stored encrypted, one per employee. Matching is the straight-line distance between two codes.
- Liveness: the server hands out a one-time challenge ("blink", "turn left" ...). The browser must show it and send
  3 to 10 frames taken while doing it. The server checks the challenge is fresh and unused and that the frames
  look like one real person (close to each other, but not identical copies of a still image).
  This stops casual tricks; a stronger check inside the AI service comes with the final server.
"""

import json
import math
import random
import uuid
from datetime import timedelta

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_value, encrypt_value
from app.core.timeutil import utcnow
from app.models import Employee, FaceChallenge, FaceProfile, Role, User
from app.services import audit, notifications

DIMENSIONS = 128
MIN_FRAMES, MAX_FRAMES = 3, 10
CHALLENGE_SECONDS = 60
TOKEN_SECONDS = 120
ACTIONS = ["blink", "turn_left", "turn_right", "smile", "nod"]
IDENTIFY_MARGIN = 0.04  # the best match must beat the second best by this much, or nobody is picked


# ---------------------------------------------------------------- vectors


def _check_vector(vector: list[float]) -> list[float]:
    if len(vector) != DIMENSIONS or any((not isinstance(x, (int, float))) or not math.isfinite(x) or abs(x) > 5 for x in vector):
        raise HTTPException(422, "That is not a valid face code.")
    return [float(x) for x in vector]


def distance(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b, strict=True)))


def _mean(vectors: list[list[float]]) -> list[float]:
    return [sum(v[i] for v in vectors) / len(vectors) for i in range(DIMENSIONS)]


def combine_frames(frames: list[list[float]]) -> list[float]:
    """Check the frames look like one live person and return their average code."""
    if not MIN_FRAMES <= len(frames) <= MAX_FRAMES:
        raise HTTPException(422, f"Send {MIN_FRAMES} to {MAX_FRAMES} frames.")
    vectors = [_check_vector(f) for f in frames]
    centre = _mean(vectors)
    spread = [distance(v, centre) for v in vectors]
    if max(spread) > settings.face_match_threshold:
        raise HTTPException(422, "The frames do not show one steady face. Try again.")
    if max(spread) < 1e-4:
        raise HTTPException(422, "Liveness check failed. Look at the camera and try again.")
    return centre


def _stored(profile: FaceProfile) -> list[float] | None:
    raw = decrypt_value(profile.encoding_encrypted)
    return json.loads(raw) if raw else None


# ---------------------------------------------------------------- challenges


def new_challenge(db: Session, employee: Employee | None) -> FaceChallenge:
    now = utcnow()
    challenge = FaceChallenge(
        employee_id=employee.id if employee else None, action=random.choice(ACTIONS), created_at=now,
        expires_at=now + timedelta(seconds=CHALLENGE_SECONDS),
    )
    db.add(challenge)
    db.flush()
    return challenge


def use_challenge(db: Session, challenge_id: uuid.UUID, employee: Employee | None) -> None:
    challenge = db.get(FaceChallenge, challenge_id)
    if (
        challenge is None or challenge.used_at is not None or challenge.expires_at < utcnow()
        or (challenge.employee_id is not None and (employee is None or challenge.employee_id != employee.id))
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "The liveness check expired. Start again.")
    challenge.used_at = utcnow()
    db.flush()


# ---------------------------------------------------------------- enrolment


def profile_for(db: Session, employee_id: uuid.UUID) -> FaceProfile | None:
    return db.scalar(select(FaceProfile).where(FaceProfile.employee_id == employee_id))


def _other_profiles(db: Session, employee_id: uuid.UUID | None):
    query = select(FaceProfile, Employee).join(Employee, Employee.id == FaceProfile.employee_id).where(Employee.status != "inactive")
    if employee_id is not None:
        query = query.where(FaceProfile.employee_id != employee_id)
    return db.execute(query).all()


def enrol(db: Session, employee: Employee, frames: list[list[float]], challenge_id: uuid.UUID, actor: User, request=None) -> FaceProfile:
    use_challenge(db, challenge_id, employee)
    code = combine_frames(frames)
    for other, owner in _other_profiles(db, employee.id):
        stored = _stored(other)
        if stored and distance(code, stored) < settings.face_match_threshold:
            audit.record(db, "face_duplicate", user=actor, entity="employee", entity_id=employee.id,
                         details={"matches": owner.employee_code}, request=request)
            _alert(db, employee, kind="face_duplicate", title=f"{employee.full_name} tried to enrol a face that belongs to {owner.full_name}",
                   body="One face can only be linked to one account.")
            db.commit()
            raise HTTPException(status.HTTP_409_CONFLICT, "This face is already enrolled for another employee. HR has been told.")
    profile = profile_for(db, employee.id)
    if profile is None:
        profile = FaceProfile(employee_id=employee.id, encoding_encrypted="", samples=len(frames))
        db.add(profile)
    profile.encoding_encrypted = encrypt_value(json.dumps(code)) or ""
    profile.samples = len(frames)
    profile.enrolled_by_id = actor.id
    profile.updated_at = utcnow()
    audit.record(db, "face_enrolled", user=actor, entity="employee", entity_id=employee.id, request=request)
    db.flush()
    return profile


def reset(db: Session, employee: Employee, actor: User, request=None) -> None:
    profile = profile_for(db, employee.id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This employee has no face enrolled.")
    db.delete(profile)
    audit.record(db, "face_reset", user=actor, entity="employee", entity_id=employee.id, request=request)


# ---------------------------------------------------------------- matching


def _alert(db: Session, employee: Employee, *, kind: str, title: str, body: str | None = None) -> None:
    """Tell the branch manager and everyone with the Super Admin or HR role."""
    recipients: set[uuid.UUID] = set()
    if employee.branch and employee.branch.manager_id:
        recipients.add(employee.branch.manager_id)
    staff = select(User.id).join(Role, Role.id == User.role_id).where(Role.key.in_(["super_admin", "hr_manager"]), User.is_active.is_(True))
    recipients.update(db.scalars(staff))
    bucket = utcnow().strftime("%Y%m%d%H%M")
    for user_id in recipients:
        notifications.notify(db, user_id, kind=kind, title=title, body=body, category="alert", severity="warning", link="/employees",
                             entity="employee", entity_id=employee.id, dedupe_key=f"{kind}:{employee.id}:{bucket}")


def verify(
    db: Session, employee: Employee, frames: list[list[float]], challenge_id: uuid.UUID, request=None,
) -> tuple[bool, float | None, str | None]:
    """1:1 check of the signed-in employee. Returns (matched, distance, token)."""
    profile = profile_for(db, employee.id)
    if profile is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Enrol your face first.")
    use_challenge(db, challenge_id, employee)
    code = combine_frames(frames)
    stored = _stored(profile)
    gap = distance(code, stored) if stored else None
    if gap is not None and gap < settings.face_match_threshold:
        return True, gap, make_token(employee.id)
    details = {"distance": round(gap, 3) if gap is not None else None}
    audit.record(db, "face_mismatch", user=employee.user, entity="employee", entity_id=employee.id, details=details, request=request)
    _alert(db, employee, kind="face_mismatch", title=f"Face did not match for {employee.full_name}",
           body="Someone may be trying to check in with another person's account.")
    db.commit()
    return False, gap, None


def identify(
    db: Session, frames: list[list[float]], challenge_id: uuid.UUID, branch_ids: list[uuid.UUID] | None, request=None,
) -> tuple[Employee | None, float | None]:
    """1:N for the kiosk: who is this? Nobody when there is no clear match."""
    use_challenge(db, challenge_id, None)
    code = combine_frames(frames)
    scored: list[tuple[float, Employee]] = []
    for profile, owner in _other_profiles(db, None):
        if branch_ids is not None and owner.branch_id not in branch_ids:
            continue
        stored = _stored(profile)
        if stored:
            scored.append((distance(code, stored), owner))
    scored.sort(key=lambda x: x[0])
    if not scored or scored[0][0] >= settings.face_match_threshold or (len(scored) > 1 and scored[1][0] - scored[0][0] < IDENTIFY_MARGIN):
        audit.record(db, "face_not_recognised", details={"best": round(scored[0][0], 3) if scored else None}, request=request)
        return None, scored[0][0] if scored else None
    return scored[0][1], scored[0][0]


# ---------------------------------------------------------------- the short-lived proof used by check-in


def make_token(employee_id: uuid.UUID) -> str:
    now = utcnow()
    payload = {"sub": str(employee_id), "type": "face", "iat": now, "exp": now + timedelta(seconds=TOKEN_SECONDS)}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def token_is_valid(token: str | None, employee_id: uuid.UUID) -> bool:
    if not token:
        return False
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return False
    return payload.get("type") == "face" and payload.get("sub") == str(employee_id)
