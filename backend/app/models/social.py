"""Team chat messages and the best score of each person in each game."""

import uuid

from sqlalchemy import ForeignKey, Index, Integer, LargeBinary, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class ChatMessage(UUIDPk, Timestamps, Base):
    """channel: "all" (the whole company), "branch" (branch_id) or "dm" (recipient_id)."""

    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_channel_time", "channel", "branch_id", "created_at"),)

    channel: Mapped[str] = mapped_column(String(10), nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"))
    recipient_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(String(1000), nullable=False)  # may be empty when a file is sent

    attachment: Mapped["ChatAttachment | None"] = relationship(back_populates="message", uselist=False, cascade="all, delete-orphan", lazy="joined")


class ChatAttachment(UUIDPk, Base):
    """One file on a chat message (up to max_chat_file_mb). Bytes live in the database, like task attachments."""

    __tablename__ = "chat_attachments"

    message_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("chat_messages.id", ondelete="CASCADE"), unique=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)

    message: Mapped[ChatMessage] = relationship(back_populates="attachment")


class GameScore(UUIDPk, Timestamps, Base):
    __tablename__ = "game_scores"
    __table_args__ = (UniqueConstraint("user_id", "game", name="uq_game_scores_user_game"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    game: Mapped[str] = mapped_column(String(20), nullable=False)  # snake | 2048 | memory
    best: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plays: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Recognition(UUIDPk, Timestamps, Base):
    """A manager's short praise for an employee, shown on the recognition wall."""

    __tablename__ = "recognitions"

    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False)
    from_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    badge: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(String(300), nullable=False)

    employee = relationship("Employee", lazy="joined")
    from_user = relationship("User", lazy="joined")
