import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class Employee(UUIDPk, Timestamps, Base):
    __tablename__ = "employees"

    employee_code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)  # EMP001
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), unique=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id"), index=True, nullable=False)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    gender: Mapped[str | None] = mapped_column(String(20))  # male | female | other
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    cnic_encrypted: Mapped[str | None] = mapped_column(Text)  # NFR-02: CNIC stored encrypted
    address: Mapped[str | None] = mapped_column(Text)
    position: Mapped[str | None] = mapped_column(String(100))
    joining_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")  # active | inactive | on_leave
    shift_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("shifts.id", ondelete="SET NULL"), index=True)  # ATND-01
    photo_url: Mapped[str | None] = mapped_column(String(500))
    monthly_salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # seen only by the person, HR and the Super Admin

    user: Mapped["User | None"] = relationship(back_populates="employee")  # noqa: F821
    branch: Mapped["Branch"] = relationship(lazy="joined")  # noqa: F821
    department: Mapped["Department | None"] = relationship(lazy="joined")  # noqa: F821
    shift: Mapped["Shift | None"] = relationship(lazy="joined")  # noqa: F821
