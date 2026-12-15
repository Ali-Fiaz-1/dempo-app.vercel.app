"""Part 3.4: a request to watch an employee's screen or webcam live (WebRTC).

The employee must accept, and the browser asks again (screen or camera permission). The video goes straight from the
employee's browser to the viewer's browser; the server only passes the small set-up messages (`signals`) and keeps this log.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import UUIDPk


class ViewSession(UUIDPk, Base):
    __tablename__ = "view_sessions"

    viewer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    target_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # screen | webcam
    # requested | accepted | declined | ended | expired
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="requested", index=True)
    signals: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # [{n, from, type, data}]
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, index=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_reason: Mapped[str | None] = mapped_column(String(30))  # viewer | employee | lost | declined | expired
    viewer_ping_at: Mapped[datetime | None] = mapped_column(DateTime)
    target_ping_at: Mapped[datetime | None] = mapped_column(DateTime)

    viewer: Mapped["User | None"] = relationship(foreign_keys=[viewer_id], lazy="joined")  # noqa: F821
    target_user: Mapped["User"] = relationship(foreign_keys=[target_user_id], lazy="joined")  # noqa: F821
    employee: Mapped["Employee"] = relationship(lazy="joined")  # noqa: F821
