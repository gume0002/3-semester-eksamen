"""Medlemmets egne tickets og mailhistorik (US2, FR-007, FR-019–020).

Medlemsstedet kommer altid fra sessionen (Actor), aldrig fra klientinput. En ticket hos et
andet sted behandles som ikke-eksisterende (404), så ID'er ikke afslører andre steders sager.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.data.models import Booking, Inquiry, Ticket
from app.data.repositories import bookings as booking_repo
from app.data.repositories import mail as mail_repo
from app.data.repositories import tickets as repo
from app.services.errors import NotFound


@dataclass(frozen=True)
class TicketView:
    ticket: Ticket
    inquiry: Inquiry
    source_mail_status: str
    offer_sent: bool  # visning: »Ny« / »Sendt tilbud« for åbne tickets (ændrer ikke ticketens tilstand)


@dataclass(frozen=True)
class Page:
    items: list
    page: int
    page_size: int
    total: int


def list_own(db: Session, site_id: uuid.UUID, state: str | None, page: int, page_size: int,
             offer_sent: bool | None = None) -> Page:
    rows, total = repo.list_for_site(db, site_id, state, page_size, (page - 1) * page_size, offer_sent)
    return Page([TicketView(*r) for r in rows], page, page_size, total)


def get_own(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID) -> TicketView:
    row = repo.get_for_site(db, site_id, ticket_id)
    if row is None:
        raise NotFound("Gruppeforespørgslen findes ikke", code="ticket_not_found")
    return TicketView(*row)


def list_own_messages(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, page: int, page_size: int) -> Page:
    get_own(db, site_id, ticket_id)
    items, total = mail_repo.list_for_ticket(db, ticket_id, page_size, (page - 1) * page_size)
    return Page(items, page, page_size, total)



def booking_for(db: Session, ticket_id: uuid.UUID) -> Booking | None:
    return booking_repo.get_for_ticket(db, ticket_id)
