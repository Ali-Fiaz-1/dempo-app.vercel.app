"""Database engine, session factory and declarative base."""

import os
from collections.abc import Generator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

# Stable constraint names so Alembic migrations work the same on PostgreSQL and SQLite.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


_connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
# Serverless hosts (Vercel sets VERCEL=1) freeze instances between requests, so pooled connections would go
# stale; open one connection per request there instead.
_pool_args = {"poolclass": NullPool} if os.getenv("VERCEL") else {"pool_pre_ping": True}
if not os.getenv("VERCEL") and ":memory:" not in settings.database_url and settings.database_url != "sqlite://":
    # NFR-01 / NFR-07: 100 people online. The default (5 + 10 overflow) ran out under load; 40 requests run at the same time.
    _pool_args.update(pool_size=20, max_overflow=30, pool_timeout=20)
engine = create_engine(settings.database_url, connect_args=_connect_args, **_pool_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
