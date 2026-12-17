"""Team chat: everyone, my branch, or one colleague. Plain text, polled by the app every few seconds."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select

from app.api.deps import CurrentUser, DbSession, has_permission
from app.core.permissions import P
from app.core.timeutil import utcnow
from app.models import ChatMessage, User
from app.schemas.common import ORMModel, UtcDatetime
from app.services import audit

router = APIRouter(prefix="/chat", tags=["Chat"])

Channel = Literal["all", "branch", "dm"]
BURST_LIMIT = 8  # messages per 10 seconds per person


class SenderOut(ORMModel):
    id: uuid.UUID
    full_name: str
    nickname: str | None = None
    avatar_url: str | None = None


class MessageOut(BaseModel):
    id: uuid.UUID
    channel: Channel
    sender: SenderOut
    recipient_id: uuid.UUID | None
    body: str
    created_at: UtcDatetime
    mine: bool
    can_delete: bool


class MessageIn(BaseModel):
    channel: Channel
    recipient_id: uuid.UUID | None = None
    body: str = Field(min_length=1, max_length=1000)


class PersonOut(ORMModel):
    id: uuid.UUID
    full_name: str
    nickname: str | None = None
    avatar_url: str | None = None
    branch_name: str | None = None


def _moderator(user: User) -> bool:
    return has_permission(user, P.EMPLOYEES_MANAGE)  # HR and the Super Admin


def _out(user: User, m: ChatMessage, senders: dict) -> MessageOut:
    return MessageOut(
        id=m.id,
        channel=m.channel,
        sender=SenderOut.model_validate(senders[m.sender_id]),
        recipient_id=m.recipient_id,
        body=m.body,
        created_at=m.created_at,
        mine=m.sender_id == user.id,
        can_delete=m.sender_id == user.id or _moderator(user),
    )


def _scope(user: User, channel: str, with_user: uuid.UUID | None):
    if channel == "all":
        return ChatMessage.channel == "all"
    if channel == "branch":
        if user.branch_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are not in a branch, so there is no branch chat for you. Use Everyone.")
        return and_(ChatMessage.channel == "branch", ChatMessage.branch_id == user.branch_id)
    if with_user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose the colleague.")
    return and_(
        ChatMessage.channel == "dm",
        or_(
            and_(ChatMessage.sender_id == user.id, ChatMessage.recipient_id == with_user),
            and_(ChatMessage.sender_id == with_user, ChatMessage.recipient_id == user.id),
        ),
    )


@router.get("/people", response_model=list[PersonOut], summary="Colleagues I can write to")
def people(user: CurrentUser, db: DbSession, q: str | None = None) -> list[PersonOut]:
    query = select(User).where(User.is_active.is_(True), User.id != user.id).order_by(User.full_name).limit(200)
    if q:
        query = query.where(User.full_name.ilike(f"%{q.strip()}%"))
    return [
        PersonOut(id=u.id, full_name=u.full_name, nickname=u.nickname, avatar_url=u.avatar_url, branch_name=u.branch.name if u.branch else None)
        for u in db.scalars(query).unique()
    ]


@router.get("/messages", response_model=list[MessageOut], summary="Messages of one conversation, oldest first (newest 100, or those after a time)")
def messages(user: CurrentUser, db: DbSession, channel: Channel = "all", with_user: uuid.UUID | None = None, after: datetime | None = None) -> list[MessageOut]:
    query = select(ChatMessage).where(_scope(user, channel, with_user))
    if after is not None:
        rows = list(db.scalars(query.where(ChatMessage.created_at > after.replace(tzinfo=None)).order_by(ChatMessage.created_at).limit(200)))
    else:
        rows = list(db.scalars(query.order_by(ChatMessage.created_at.desc()).limit(100)))[::-1]
    senders = {u.id: u for u in db.scalars(select(User).where(User.id.in_({m.sender_id for m in rows} or {user.id}))).unique()}
    return [_out(user, m, senders) for m in rows]


@router.post("/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED, summary="Send a message")
def send(body: MessageIn, user: CurrentUser, db: DbSession) -> MessageOut:
    text = body.body.strip()
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The message is empty.")
    recent = db.scalar(
        select(func.count()).select_from(ChatMessage).where(ChatMessage.sender_id == user.id, ChatMessage.created_at > utcnow() - timedelta(seconds=10))
    )
    if (recent or 0) >= BURST_LIMIT:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Slow down a little.")
    message = ChatMessage(channel=body.channel, sender_id=user.id, body=text)
    if body.channel == "branch":
        if user.branch_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "You are not in a branch.")
        message.branch_id = user.branch_id
    elif body.channel == "dm":
        target = db.get(User, body.recipient_id) if body.recipient_id else None
        if target is None or not target.is_active or target.id == user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Colleague not found.")
        message.recipient_id = target.id
    db.add(message)
    db.commit()
    db.refresh(message)
    return _out(user, message, {user.id: user})


@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete my message (HR and the Super Admin can delete any)")
def delete_message(message_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> None:
    message = db.get(ChatMessage, message_id)
    if message is None or (message.sender_id != user.id and not _moderator(user)) or (message.channel == "dm" and message.sender_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")  # private DMs are never visible to a moderator
    if message.sender_id != user.id:
        audit.record(db, "chat_message_deleted", user=user, entity="chat", entity_id=message.id, details={"sender_id": str(message.sender_id)}, request=request)
    db.delete(message)
    db.commit()
