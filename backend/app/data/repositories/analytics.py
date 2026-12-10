"""Analysedata: én række pr. forespørgsel i ÉN SQL-sætning (konsistent snapshot, ingen dobbelttælling).

Tickets aggregeres pr. forespørgsel i en underforespørgsel, før der joines, så op til tre tickets
aldrig ganger efterspørgsel eller konvertering op. Kun tælle- og statusfelter hentes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Row, case, func, select
from sqlalchemy.orm import Session

from app.data.models import Booking, Inquiry, Ticket


def inquiry_rows(db: Session, received_from: datetime | None, received_to: datetime | None,
                 group_type: str | None) -> list[Row]:
    ticket_counts = (
        select(
            Ticket.inquiry_id.label("inquiry_id"),
            func.count().label("tickets"),
            func.count(case((Ticket.state == "open", 1))).label("open_tickets"),
            func.count(case((Ticket.state == "closed_without_booking", 1))).label("closed_tickets"),
        )
        .group_by(Ticket.inquiry_id)
        .subquery()
    )
    query = (
        select(
            Inquiry.received_at, Inquiry.group_type, Inquiry.first_confirmed_at, Inquiry.outcome_known,
            func.coalesce(ticket_counts.c.tickets, 0).label("tickets"),
            func.coalesce(ticket_counts.c.open_tickets, 0).label("open_tickets"),
            func.coalesce(ticket_counts.c.closed_tickets, 0).label("closed_tickets"),
            Booking.status.label("booking_status"),
        )
        .outerjoin(ticket_counts, ticket_counts.c.inquiry_id == Inquiry.id)
        .outerjoin(Booking, Booking.inquiry_id == Inquiry.id)  # højst én booking pr. forespørgsel
    )
    if received_from is not None:
        query = query.where(Inquiry.received_at >= received_from)
    if received_to is not None:
        query = query.where(Inquiry.received_at < received_to)
    if group_type:
        query = query.where(Inquiry.group_type == group_type)
    return list(db.execute(query).all())
