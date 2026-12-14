import uuid
from datetime import date, datetime, time

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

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
    grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    break_allowance_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)


class Holiday(UUIDPk, Timestamps, Base):
    """ATND-08: a holiday for one branch, or for every branch when branch_id is empty."""

    __tablename__ = "holidays"

    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    holiday_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class Attendance(UUIDPk, Timestamps, Base):
    """ATND-03/04/10: one row per employee and working day. Times are stored in UTC; the day is the local date.

    status: present | late | absent. Leave, holiday and weekly-off days are worked out from the leave and holiday
    tables when the calendar is built, so they need no row here.
    """

    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("employee_id", "work_date", name="uq_attendance_employee_date"),)

    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime)
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime)
    check_in_source: Mapped[str | None] = mapped_column(String(10))  # manual | camera
    check_out_source: Mapped[str | None] = mapped_column(String(10))  # manual | camera | auto (day closed at shift end)
    presence_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # webcam showed a person at check-in
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="present")
    late_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    early_exit_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    present_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # minutes inside the shift (Annex B.3)
    # ATND-02, ATND-05: filled from the AI's seat-zone results
    last_detected_at: Mapped[datetime | None] = mapped_column(DateTime)  # the last time the employee was seen at their seat
    break_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # absences of 5 minutes or more in the shift
    break_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    corrected_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    corrected_at: Mapped[datetime | None] = mapped_column(DateTime)
    correction_reason: Mapped[str | None] = mapped_column(String(300))

    employee: Mapped["Employee"] = relationship(lazy="joined")  # noqa: F821


class LeavePolicy(Base):
    """ATND-09: yearly quota in days for each leave type. Edited by the Super Admin or HR."""

    __tablename__ = "leave_policies"

    leave_type: Mapped[str] = mapped_column(String(20), primary_key=True)  # annual | sick | casual
    yearly_days: Mapped[int] = mapped_column(Integer, nullable=False)


class LeaveRequest(UUIDPk, Timestamps, Base):
    """ATND-09: a leave request that the Branch Manager or HR approves or rejects."""

    __tablename__ = "leave_requests"

    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False)
    leave_type: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)  # working days in the range (weekly offs and holidays excluded)
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="pending")  # pending | approved | rejected | cancelled
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    decision_comment: Mapped[str | None] = mapped_column(String(300))

    employee: Mapped["Employee"] = relationship(lazy="joined")  # noqa: F821
    decided_by: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821
