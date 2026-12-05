from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, Session

from .config import database_url


class Base(DeclarativeBase):
    pass


def make_engine() -> Engine:
    try:
        return create_engine(
            database_url(),
            pool_pre_ping=True,
            hide_parameters=True,
            connect_args={"connect_timeout": 5, "options": "-c timezone=UTC"},
        )
    except (ArgumentError, ValueError):
        raise RuntimeError("DATABASE_URL has an invalid connection string.") from None


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session
