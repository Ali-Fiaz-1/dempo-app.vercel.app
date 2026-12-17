"""Alerts (Part 4.2, ALRT-01 to ALRT-10).

One row per alert. Who got it is kept in the notification centre (a `Notification` for each recipient points at the
alert). The history screen (ALRT-07) lists these rows by type, severity, date and employee, and stores who acknowledged
an alert and when.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import UUIDPk


class Alert(UUIDPk, Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_kind_employee_time", "kind", "employee_id", "triggered_at"),)

    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)  # low | medium | high | critical
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="SET NULL"), index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    entity: Mapped[str | None] = mapped_column(String(30))  # camera | zone | employee
    entity_id: Mapped[str | None] = mapped_column(String(64))
    link: Mapped[str | None] = mapped_column(String(300))
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)  # one alert per key, e.g. a score drop per day and point
    triggered_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    acknowledged_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)

    employee: Mapped["Employee | None"] = relationship(lazy="joined")  # noqa: F821
    branch: Mapped["Branch | None"] = relationship(lazy="joined")  # noqa: F821
    acknowledged_by: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821
