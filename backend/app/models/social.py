"""Team chat messages and the best score of each person in each game."""

import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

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
    body: Mapped[str] = mapped_column(String(1000), nullable=False)


class GameScore(UUIDPk, Timestamps, Base):
    __tablename__ = "game_scores"
    __table_args__ = (UniqueConstraint("user_id", "game", name="uq_game_scores_user_game"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    game: Mapped[str] = mapped_column(String(20), nullable=False)  # snake | 2048 | memory
    best: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plays: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
