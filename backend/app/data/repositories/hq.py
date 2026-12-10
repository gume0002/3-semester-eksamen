"""Hovedkontorets læseforespørgsler. Henter kun de kolonner, HQ må se (ingen kontakt- eller mailfelter)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Row, func, select
from sqlalchemy.orm import Session

from app.data.models import Booking, Inquiry, Ticket

INQUIRY_COLUMNS = (
    Inquiry.id, Inquiry.received_at, Inquiry.group_type, Inquiry.people, Inquiry.arrival, Inquiry.departure,
    Inquiry.first_confirmed_at, Inquiry.outcome_known,
)


def _filters(received_from: datetime | None, received_to: datetime | None, group_type: str | None) -> list:
    conditions = []
    if received_from is not None:
        conditions.append(Inquiry.received_at >= received_from)
    if received_to is not None:
        conditions.append(Inquiry.received_at < received_to)
    if group_type:
        conditions.append(Inquiry.group_type == group_type)
    return conditions


def list_inquiries(db: Session, received_from, received_to, group_type, limit: int, offset: int) -> tuple[list[Row], int]:
    conditions = _filters(received_from, received_to, group_type)
    total = db.scalar(select(func.count()).select_from(Inquiry).where(*conditions)) or 0
    rows = db.execute(
        select(*INQUIRY_COLUMNS).where(*conditions)
        .order_by(Inquiry.received_at.desc(), Inquiry.id).limit(limit).offset(offset)
    ).all()
    return list(rows), total


def get_inquiry(db: Session, inquiry_id: uuid.UUID) -> Row | None:
    return db.execute(select(*INQUIRY_COLUMNS).where(Inquiry.id == inquiry_id)).first()


def tickets_for(db: Session, inquiry_ids: list[uuid.UUID]) -> list[Row]:
    if not inquiry_ids:
        return []
    return list(db.execute(
        select(Ticket.inquiry_id, Ticket.id, Ticket.member_site_id, Ticket.state, Ticket.close_reason)
        .where(Ticket.inquiry_id.in_(inquiry_ids)).order_by(Ticket.inquiry_id, Ticket.created_at, Ticket.id)
    ).all())


def bookings_for(db: Session, inquiry_ids: list[uuid.UUID]) -> list[Row]:
    if not inquiry_ids:
        return []
    return list(db.execute(
        select(Booking.inquiry_id, Booking.member_site_id, Booking.arrival, Booking.departure, Booking.status)
        .where(Booking.inquiry_id.in_(inquiry_ids))
    ).all())
