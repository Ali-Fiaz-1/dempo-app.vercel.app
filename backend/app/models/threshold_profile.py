"""AI threshold profiles (POST-04): Desk, Call centre, Standing/Field, edited by the Super Admin.

A profile holds the posture and movement limits of Annex B.2. It is assigned to departments (`Department.threshold_profile_id`)
and to positions (job titles, `positions`). For an employee: the profile of their position wins, then their department's,
then the default profile.
"""

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class ThresholdProfile(UUIDPk, Timestamps, Base):
    __tablename__ = "threshold_profiles"

    name: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_neck_deg: Mapped[float] = mapped_column(Float, nullable=False, default=30)
    max_torso_lean_deg: Mapped[float] = mapped_column(Float, nullable=False, default=20)
    max_shoulder_tilt_deg: Mapped[float] = mapped_column(Float, nullable=False, default=10)
    movement_limit: Mapped[float] = mapped_column(Float, nullable=False, default=0.03)  # shoulder widths per frame
    idle_after_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    inactive_after_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    positions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
