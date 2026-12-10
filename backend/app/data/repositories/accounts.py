"""Dataadgang for konti og login-sessioner."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.data.models import Account, AuthSession


def get_account_by_login(db: Session, login_normalized: str) -> Account | None:
    return db.scalar(select(Account).where(Account.login_normalized == login_normalized))


def get_account(db: Session, account_id: uuid.UUID) -> Account | None:
    return db.get(Account, account_id)


def add_session(db: Session, auth_session: AuthSession) -> None:
    db.add(auth_session)


def get_session_with_account(db: Session, id_hash: str) -> tuple[AuthSession, Account] | None:
    row = db.execute(
        select(AuthSession, Account)
        .join(Account, Account.id == AuthSession.account_id)
        .where(AuthSession.id_hash == id_hash)
    ).first()
    return (row[0], row[1]) if row else None


def revoke_session(db: Session, id_hash: str, now: datetime) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.id_hash == id_hash, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
