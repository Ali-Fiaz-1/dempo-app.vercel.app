"""Web Push subscriptions (ALRT-08)."""

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import PushSubscription
from app.services import push

router = APIRouter(prefix="/push", tags=["Web Push"])


class PublicKey(BaseModel):
    enabled: bool
    public_key: str | None


class SubscribeIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    p256dh: str = Field(min_length=10, max_length=200)
    auth: str = Field(min_length=4, max_length=100)
    user_agent: str | None = Field(default=None, max_length=300)


class UnsubscribeIn(BaseModel):
    endpoint: str


@router.get("/public-key", response_model=PublicKey, summary="Is push available, and the key the browser needs")
def public_key() -> PublicKey:
    from app.core.config import settings

    return PublicKey(enabled=push.enabled(), public_key=settings.vapid_public_key if push.enabled() else None)


@router.post("/subscribe", status_code=204, summary="Allow push on this browser or installed app")
def subscribe(body: SubscribeIn, user: CurrentUser, db: DbSession) -> None:
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint, p256dh=body.p256dh, auth=body.auth, user_id=user.id, user_agent=body.user_agent)
        db.add(sub)
    else:  # the same browser, maybe signed in as someone else now
        sub.user_id, sub.p256dh, sub.auth, sub.user_agent = user.id, body.p256dh, body.auth, body.user_agent
    db.commit()


@router.post("/unsubscribe", status_code=204, summary="Turn push off on this browser")
def unsubscribe(body: UnsubscribeIn, user: CurrentUser, db: DbSession) -> None:
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint, PushSubscription.user_id == user.id))
    if sub is not None:
        db.delete(sub)
        db.commit()
