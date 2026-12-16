import uuid
from datetime import time

from sqlalchemy import JSON, ForeignKey, String, Text, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk

# Python weekday numbers: Monday=0 ... Sunday=6. Default: Sunday off (BRCH-03).
DEFAULT_WORKING_DAYS = [0, 1, 2, 3, 4, 5]


class Branch(UUIDPk, Timestamps, Base):
    __tablename__ = "branches"

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    address: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")  # active | inactive
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", use_alter=True)
    )
    work_start: Mapped[time] = mapped_column(Time, nullable=False, default=time(9, 0))
    work_end: Mapped[time] = mapped_column(Time, nullable=False, default=time(18, 0))
    # Office network rule: when not empty, employees may check in and out only from these IP ranges (CIDR).
    office_networks: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # Face rule (Part 3.1): button = no face needed | face_or_button = face optional | face = face required.
    face_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="button", server_default="button")
    working_days: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=lambda: list(DEFAULT_WORKING_DAYS))

    manager: Mapped["User | None"] = relationship(foreign_keys=[manager_id], lazy="joined")  # noqa: F821
    departments: Mapped[list["Department"]] = relationship(back_populates="branch", order_by="Department.name")


class Department(UUIDPk, Timestamps, Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("branch_id", "name", name="uq_departments_branch_name"),)

    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    head_name: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    # POST-04: the AI threshold profile of this department; empty = the default profile
    threshold_profile_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("threshold_profiles.id", ondelete="SET NULL"))

    branch: Mapped[Branch] = relationship(back_populates="departments")
