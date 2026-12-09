"""Dataadgang for bookinger og låsning af en forespørgsels sager.

Låserækkefølge ved alle udfaldsændringer (data-model.md): først forespørgslen, derefter dens
tickets sorteret efter ID, derefter bookingen. Den faste rækkefølge forhindrer deadlocks.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models import Booking, Inquiry, MailMessage, Ticket


def lock_inquiry(db: Session, inquiry_id: uuid.UUID) -> Inquiry:
    return db.scalar(select(Inquiry).where(Inquiry.id == inquiry_id).with_for_update())


def lock_tickets(db: Session, inquiry_id: uuid.UUID) -> list[Ticket]:
    return list(db.scalars(select(Ticket).where(Ticket.inquiry_id == inquiry_id).order_by(Ticket.id).with_for_update()))


def lock_booking_for_inquiry(db: Session, inquiry_id: uuid.UUID) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.inquiry_id == inquiry_id).with_for_update())


def get_for_site(db: Session, site_id: uuid.UUID, booking_id: uuid.UUID) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.id == booking_id, Booking.member_site_id == site_id))


def get_for_ticket(db: Session, ticket_id: uuid.UUID) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.ticket_id == ticket_id))


def confirmation_for(db: Session, booking_id: uuid.UUID) -> MailMessage | None:
    return db.scalar(
        select(MailMessage).where(MailMessage.booking_id == booking_id, MailMessage.kind == "booking_confirmation")
    )


def confirmed_for_site(db: Session, site_id: uuid.UUID, start: date, end: date) -> list[tuple[Booking, Ticket]]:
    """Gældende (ikke aflyste) bookinger hos stedet, der overlapper [start, end)."""
    rows = db.execute(
        select(Booking, Ticket)
        .join(Ticket, Ticket.id == Booking.ticket_id)
        .where(
            Booking.member_site_id == site_id,
            Booking.status == "confirmed",
            Booking.arrival < end,
            Booking.departure > start,
        )
        .order_by(Booking.arrival, Booking.id)
    ).all()
    return [tuple(r) for r in rows]
