"""Dataadgang for medlemssteder."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models import MemberSite


def list_active(db: Session) -> list[MemberSite]:
    return list(db.scalars(select(MemberSite).where(MemberSite.active).order_by(MemberSite.name)))


def get_active_by_ids(db: Session, ids: Iterable[uuid.UUID]) -> list[MemberSite]:
    ids = list(ids)
    if not ids:
        return []
    return list(db.scalars(select(MemberSite).where(MemberSite.id.in_(ids), MemberSite.active)))
