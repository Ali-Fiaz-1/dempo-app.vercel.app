"""Office games: the best score of each person and a company leaderboard. The games themselves run in the browser."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import GameScore, User

router = APIRouter(prefix="/games", tags=["Games"])
Game = Literal["snake", "2048", "memory"]
GAMES = ("snake", "2048", "memory")


class ScoreIn(BaseModel):
    game: Game
    score: int = Field(ge=0, le=10_000_000)


class Entry(BaseModel):
    name: str
    best: int
    mine: bool


class Board(BaseModel):
    game: Game
    my_best: int
    my_plays: int
    top: list[Entry]


@router.get("", response_model=list[Board], summary="My best and the top 10 of every game")
def boards(user: CurrentUser, db: DbSession) -> list[Board]:
    return [_board(db, user, g) for g in GAMES]


@router.post("/score", response_model=Board, summary="Report the score of a finished game (only a better score replaces the best)")
def report(body: ScoreIn, user: CurrentUser, db: DbSession) -> Board:
    row = db.scalar(select(GameScore).where(GameScore.user_id == user.id, GameScore.game == body.game))
    if row is None:
        row = GameScore(user_id=user.id, game=body.game, best=0, plays=0)
        db.add(row)
    row.plays += 1
    row.best = max(row.best, body.score)
    db.commit()
    return _board(db, user, body.game)


def _board(db, user: User, game: str) -> Board:
    rows = list(
        db.execute(
            select(GameScore, User)
            .join(User, User.id == GameScore.user_id)
            .where(GameScore.game == game, User.is_active.is_(True))
            .order_by(GameScore.best.desc())
            .limit(10)
        )
    )
    mine = db.scalar(select(GameScore).where(GameScore.user_id == user.id, GameScore.game == game))
    return Board(
        game=game,
        my_best=mine.best if mine else 0,
        my_plays=mine.plays if mine else 0,
        top=[Entry(name=u.nickname or u.full_name, best=s.best, mine=u.id == user.id) for s, u in rows if s.best > 0],
    )
