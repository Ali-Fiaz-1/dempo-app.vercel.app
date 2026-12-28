"""Office games: the best score of each person and a company leaderboard. The games themselves run in the browser."""

from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import GameScore, User
from app.services import company_settings as company

router = APIRouter(prefix="/games", tags=["Games"])
Game = Literal["snake", "2048", "memory"]
GAMES = ("snake", "2048", "memory")


# What a finished game can really score. Anything else did not come from the game, so it is not saved.
#   snake: 10 points per dot, at most 20 x 20 cells minus the 3 the snake starts with
#   2048: every merge adds a tile of at least 4, so the score is a multiple of 4 (a 4x4 board tops out near 3.9 million)
#   memory: 500 minus 15 per turn minus 1 per second, never below 10 and never above 500
MAX_SCORE = {"snake": 3970, "2048": 4_000_000, "memory": 500}


def check_score(game: str, score: int) -> None:
    ok = 0 < score <= MAX_SCORE[game] and (game != "snake" or score % 10 == 0) and (game != "2048" or score % 4 == 0) and (game != "memory" or score >= 10)
    if not ok:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That score is not possible in this game, so it was not saved.")


class ScoreIn(BaseModel):
    game: Game
    score: int = Field(ge=0, le=10_000_000)


class Entry(BaseModel):
    name: str
    best: int
    mine: bool


class Board(BaseModel):
    game: Game
    enabled: bool = True
    my_best: int
    my_plays: int
    top: list[Entry]


@router.get("", response_model=list[Board], summary="My best and the top 10 of every game")
def boards(user: CurrentUser, db: DbSession) -> list[Board]:
    return [_board(db, user, g) for g in GAMES]


@router.post("/score", response_model=Board, summary="Report the score of a finished game (only a better score replaces the best)")
def report(body: ScoreIn, user: CurrentUser, db: DbSession) -> Board:
    if not company.get(db).games_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The games are switched off by your company.")
    check_score(body.game, body.score)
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
        enabled=company.get(db).games_enabled,
        my_best=mine.best if mine else 0,
        my_plays=mine.plays if mine else 0,
        top=[Entry(name=u.nickname or u.full_name, best=s.best, mine=u.id == user.id) for s, u in rows if s.best > 0],
    )
