"""AI threshold profiles (POST-04): the three starting profiles and which one applies to an employee."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Department, Employee, ThresholdProfile

# Starting values. Desk is Annex B.2 exactly; the others are first guesses for those kinds of work, tuned with the
# Client's clips in the measurement rounds. The Super Admin can change all of them.
STARTING_PROFILES = [
    {"name": "Desk", "is_default": True, "description": "Seated computer work. The Annex B starting values.",
     "max_neck_deg": 30, "max_torso_lean_deg": 20, "max_shoulder_tilt_deg": 10, "movement_limit": 0.03,
     "idle_after_minutes": 3, "inactive_after_minutes": 15},
    {"name": "Call centre", "is_default": False,
     "description": "Seated, talking on a headset: less hand movement, the head turns more.",
     "max_neck_deg": 35, "max_torso_lean_deg": 20, "max_shoulder_tilt_deg": 12, "movement_limit": 0.02,
     "idle_after_minutes": 3, "inactive_after_minutes": 15},
    {"name": "Standing / Field", "is_default": False,
     "description": "Standing or moving work: bending to reach is normal, standing still counts sooner.",
     "max_neck_deg": 30, "max_torso_lean_deg": 25, "max_shoulder_tilt_deg": 12, "movement_limit": 0.05,
     "idle_after_minutes": 3, "inactive_after_minutes": 15},
]


def ensure_starting_profiles(db: Session) -> None:
    """Creates the three starting profiles the first time profiles are needed (no profiles at all yet)."""
    if db.scalar(select(func.count()).select_from(ThresholdProfile)):
        return
    for values in STARTING_PROFILES:
        db.add(ThresholdProfile(**values, positions=[]))
    db.flush()


def default_profile(db: Session) -> ThresholdProfile:
    ensure_starting_profiles(db)
    profile = db.scalar(select(ThresholdProfile).where(ThresholdProfile.is_default.is_(True)))
    return profile or db.scalars(select(ThresholdProfile).order_by(ThresholdProfile.created_at)).first()


def norm(position: str | None) -> str:
    return " ".join((position or "").split()).casefold()


def profile_for(db: Session, employee: Employee | None, profiles: list[ThresholdProfile] | None = None) -> ThresholdProfile:
    """The position's profile, else the department's, else the default."""
    if profiles is None:
        ensure_starting_profiles(db)
        profiles = list(db.scalars(select(ThresholdProfile)))
    if employee is not None:
        wanted = norm(employee.position)
        if wanted:
            for p in profiles:
                if wanted in {norm(x) for x in p.positions}:
                    return p
        if employee.department_id is not None:
            dept = db.get(Department, employee.department_id)
            if dept is not None and dept.threshold_profile_id is not None:
                for p in profiles:
                    if p.id == dept.threshold_profile_id:
                        return p
    return next((p for p in profiles if p.is_default), None) or default_profile(db)
