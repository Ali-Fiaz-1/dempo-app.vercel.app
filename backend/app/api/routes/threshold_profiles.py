"""AI threshold profiles (POST-04). The Super Admin edits the limits and assigns profiles to departments and positions.

The AI service gets each seat's limits with `GET /ai/cameras`; the change applies from its next camera refresh.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession, require
from app.core.permissions import P
from app.models import Branch, Department, Employee, ThresholdProfile, User
from app.schemas.threshold_profile import ProfileCreate, ProfileOptions, ProfileOut, ProfileUpdate
from app.services import audit
from app.services import threshold_profiles as tp

router = APIRouter(prefix="/threshold-profiles", tags=["AI threshold profiles"])

Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]
LIMITS = ("max_neck_deg", "max_torso_lean_deg", "max_shoulder_tilt_deg", "movement_limit", "idle_after_minutes", "inactive_after_minutes")


def _all_out(db) -> list[ProfileOut]:
    tp.ensure_starting_profiles(db)
    profiles = list(db.scalars(select(ThresholdProfile).order_by(ThresholdProfile.is_default.desc(), ThresholdProfile.name)))
    departments = list(db.scalars(select(Department)))
    counts = {p.id: 0 for p in profiles}
    for employee in db.scalars(select(Employee).where(Employee.status != "inactive")).unique():
        counts[tp.profile_for(db, employee, profiles).id] += 1
    out = []
    for p in profiles:
        item = ProfileOut.model_validate(p)
        item.department_ids = [d.id for d in departments if d.threshold_profile_id == p.id]
        item.employee_count = counts[p.id]
        out.append(item)
    return out


def _one(db, profile_id: uuid.UUID) -> ProfileOut:
    return next(p for p in _all_out(db) if p.id == profile_id)


def _check_positions(db, positions: list[str], own: uuid.UUID | None) -> None:
    for other in db.scalars(select(ThresholdProfile).where(ThresholdProfile.id != own) if own else select(ThresholdProfile)):
        clash = {tp.norm(x) for x in positions} & {tp.norm(x) for x in other.positions}
        if clash:
            raise HTTPException(status.HTTP_409_CONFLICT, f"The position is already in the profile '{other.name}'. Remove it there first.")


def _assign_departments(db, profile: ThresholdProfile, department_ids: list[uuid.UUID]) -> None:
    wanted = set(department_ids)
    found = {d.id: d for d in db.scalars(select(Department).where(Department.id.in_(wanted)))} if wanted else {}
    if len(found) != len(wanted):
        raise HTTPException(422, "A department does not exist.")
    for dept in db.scalars(select(Department).where(Department.threshold_profile_id == profile.id)):
        if dept.id not in wanted:
            dept.threshold_profile_id = None
    for dept in found.values():
        dept.threshold_profile_id = profile.id


@router.get("", response_model=list[ProfileOut], summary="List the AI threshold profiles")
def list_profiles(user: Admin, db: DbSession) -> list[ProfileOut]:
    out = _all_out(db)
    db.commit()  # keeps the starting profiles made on first use
    return out


@router.get("/options", response_model=ProfileOptions, summary="Positions and departments that can be assigned")
def options(user: Admin, db: DbSession) -> ProfileOptions:
    names = {tp.norm(p): " ".join(p.split()) for p in db.scalars(select(Employee.position).where(Employee.position.is_not(None))) if p and p.strip()}
    branches = {b.id: b.name for b in db.scalars(select(Branch))}
    departments = [
        {"id": str(d.id), "name": d.name, "branch_name": branches.get(d.branch_id, "")}
        for d in db.scalars(select(Department).order_by(Department.name))
    ]
    return ProfileOptions(positions=sorted(names.values(), key=str.casefold), departments=departments)


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED, summary="Add a profile")
def create_profile(body: ProfileCreate, user: Admin, request: Request, db: DbSession) -> ProfileOut:
    tp.ensure_starting_profiles(db)
    _check_positions(db, body.positions, None)
    profile = ThresholdProfile(**body.model_dump(exclude={"department_ids"}), is_default=False)
    db.add(profile)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A profile with that name already exists.") from exc
    _assign_departments(db, profile, body.department_ids)
    audit.record(db, "threshold_profile_created", user=user, entity="threshold_profile", entity_id=profile.id,
                 details={"name": profile.name, **{k: getattr(profile, k) for k in LIMITS}}, request=request)
    db.commit()
    return _one(db, profile.id)


@router.patch("/{profile_id}", response_model=ProfileOut, summary="Change a profile's limits, name or assignments")
def update_profile(profile_id: uuid.UUID, body: ProfileUpdate, user: Admin, request: Request, db: DbSession) -> ProfileOut:
    profile = db.get(ThresholdProfile, profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found.")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("is_default") is False and profile.is_default:
        raise HTTPException(422, "Make another profile the default instead.")
    if "positions" in changes and changes["positions"] is not None:
        _check_positions(db, changes["positions"], profile.id)
    idle = changes.get("idle_after_minutes") or profile.idle_after_minutes
    inactive = changes.get("inactive_after_minutes") or profile.inactive_after_minutes
    if inactive <= idle:
        raise HTTPException(422, "Inactive must come after Idle (more minutes).")
    before = {k: getattr(profile, k) for k in LIMITS}
    department_ids = changes.pop("department_ids", None)
    if changes.pop("is_default", None):
        for other in db.scalars(select(ThresholdProfile).where(ThresholdProfile.id != profile.id)):
            other.is_default = False
        profile.is_default = True
    for field, value in changes.items():
        if value is not None or field == "description":
            setattr(profile, field, value)
    if department_ids is not None:
        _assign_departments(db, profile, department_ids)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A profile with that name already exists.") from exc
    after = {k: getattr(profile, k) for k in LIMITS}
    audit.record(db, "threshold_profile_updated", user=user, entity="threshold_profile", entity_id=profile.id,
                 details={"name": profile.name, "changed": {k: [before[k], after[k]] for k in LIMITS if before[k] != after[k]}},
                 request=request)
    db.commit()
    return _one(db, profile.id)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a profile (not the default)")
def delete_profile(profile_id: uuid.UUID, user: Admin, request: Request, db: DbSession) -> None:
    profile = db.get(ThresholdProfile, profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found.")
    if profile.is_default:
        raise HTTPException(422, "The default profile cannot be deleted. Make another profile the default first.")
    for dept in db.scalars(select(Department).where(Department.threshold_profile_id == profile.id)):
        dept.threshold_profile_id = None
    audit.record(db, "threshold_profile_deleted", user=user, entity="threshold_profile", entity_id=profile.id,
                 details={"name": profile.name}, request=request)
    db.delete(profile)
    db.commit()
