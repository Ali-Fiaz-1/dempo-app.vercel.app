# ruff: noqa: E501
"""The help assistant: ask a question by text (the app also offers voice) and get an answer plus actions the person may confirm."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import CurrentUser, DbSession
from app.assistant import engine
from app.core.config import settings
from app.schemas.assistant import AssistantStatus, ChatIn, ChatOut
from app.services import audit

router = APIRouter(prefix="/assistant", tags=["Help assistant"])


@router.get("/status", response_model=AssistantStatus, summary="Which brain answers (claude or the built-in guide) and how many questions are left this hour")
def assistant_status(user: CurrentUser, db: DbSession) -> AssistantStatus:
    return AssistantStatus(mode=engine.mode(), per_hour=settings.assistant_per_hour, used_this_hour=engine.used_this_hour(db, user))


@router.post("/chat", response_model=ChatOut, summary="Ask the help assistant")
def chat(body: ChatIn, user: CurrentUser, request: Request, db: DbSession) -> ChatOut:
    if engine.used_this_hour(db, user) >= settings.assistant_per_hour:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"You have asked {settings.assistant_per_hour} questions this hour. Please try again a little later.")
    out = engine.respond(db, user, body)
    audit.record(db, "assistant_question", user=user, details={"mode": out.mode, "actions": len(out.actions)}, request=request)  # the question text is not stored
    db.commit()
    return out
