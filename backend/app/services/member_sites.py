"""Medlemssteder, som kunden kan vælge i formularen."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.data.models import MemberSite
from app.data.repositories import member_sites as repo


def list_selectable_sites(db: Session) -> list[MemberSite]:
    """Kun aktive steder. Mailadresser/credentials eksponeres ikke af API-skemaet."""
    return repo.list_active(db)
