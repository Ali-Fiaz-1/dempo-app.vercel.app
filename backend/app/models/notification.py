import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import Timestamps, UUIDPk


class Announcement(UUIDPk, Timestamps, Base):
    """ANNC-01: audience all, one branch, or one role (optionally inside one branch); optional expiry."""

    __tablename__ = "announcements"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    audience: Mapped[str] = mapped_column(String(10), nullable=False, default="all")  # all | branch | role
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("roles.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")  # active | withdrawn
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime)

    branch: Mapped["Branch | None"] = relationship(lazy="joined")  # noqa: F821
    role: Mapped["Role | None"] = relationship(lazy="joined")  # noqa: F821
    created_by: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821


class Notification(UUIDPk, Base):
    """ALRT-09: one entry in a user's notification centre.

    category: alert | reminder | info  (the Alerts and Reminders tabs filter on it; "All" shows everything)
    dedupe_key: the same key is never stored twice for one user, so reminders are created only once.
    """

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_user_dedupe"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(10), nullable=False, default="info")
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # task_assigned, task_due, checkin_reminder, announcement, ...
    severity: Mapped[str | None] = mapped_column(String(10))  # alerts only (Phase 3): low | medium | high | critical
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(300))  # route in the web app, e.g. /tasks/<id>
    entity: Mapped[str | None] = mapped_column(String(30))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    dedupe_key: Mapped[str | None] = mapped_column(String(120))
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
