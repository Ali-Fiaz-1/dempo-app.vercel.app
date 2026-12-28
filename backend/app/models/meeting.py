import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class Meeting(UUIDPk, Timestamps, Base):
    """A meeting with a pasted video-call link (Google Meet, Zoom ...). kind: department | team | group | one_to_one."""

    __tablename__ = "meetings"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    agenda: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)  # naive UTC
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    link: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")  # active | cancelled
    organizer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="SET NULL"))
    team_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("teams.id", ondelete="SET NULL"))
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("departments.id", ondelete="SET NULL"))

    organizer = relationship("User", foreign_keys=[organizer_id], lazy="joined")
    team = relationship("Team", lazy="joined")
    department = relationship("Department", lazy="joined")
    invitees: Mapped[list["MeetingInvitee"]] = relationship(back_populates="meeting", cascade="all, delete-orphan", lazy="selectin")


class MeetingInvitee(UUIDPk, Base):
    __tablename__ = "meeting_invitees"
    __table_args__ = (UniqueConstraint("meeting_id", "user_id", name="uq_meeting_invitee"),)

    meeting_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("meetings.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    response: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")  # pending | accepted | declined

    meeting: Mapped[Meeting] = relationship(back_populates="invitees")
    user = relationship("User", lazy="joined")
