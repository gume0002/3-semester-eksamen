"""Databaseforbindelse (dataadgangslaget).

Services modtager en SQLAlchemy-session og styrer selv commit/rollback, så
transaktionsgrænserne ligger sammen med forretningsreglerne.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import ConfigError, get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if not url:
        raise ConfigError("Miljøvariablen DATABASE_URL mangler")
    return create_engine(url, pool_pre_ping=True, pool_size=10)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI-dependency: én session pr. request. Ikke-committede ændringer rulles tilbage."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def ping(session: Session) -> None:
    """Kaster en undtagelse, hvis databasen ikke svarer."""
    session.execute(text("SELECT 1"))
