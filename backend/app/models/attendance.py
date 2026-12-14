import uuid
from datetime import date, time

from sqlalchemy import Date, ForeignKey, Integer, String, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class Shift(UUIDPk, Timestamps, Base):
    """ATND-01: a work shift of a branch. Each employee has one shift."""

    __tablename__ = "shifts"
    __table_args__ = (UniqueConstraint("branch_id", "name", name="uq_shifts_branch_name"),)

    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    break_allowance_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)


class Holiday(UUIDPk, Timestamps, Base):
    """ATND-08: a holiday for one branch, or for every branch when branch_id is empty."""

    __tablename__ = "holidays"

    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    holiday_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
