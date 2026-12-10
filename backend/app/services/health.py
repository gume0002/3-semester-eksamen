"""Readiness: kan applikationen nå sine afhængigheder?"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.data import database


def database_ready(db: Session) -> bool:
    try:
        database.ping(db)
    except Exception:
        return False
    return True
