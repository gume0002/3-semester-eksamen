"""Hovedkontorets overblik over forespørgsler, status pr. sted og bookingudfald (US4).

Opgørelser er på forespørgselsniveau. Udfaldet udledes med samme regel som i resten af systemet
(`derive_inquiry_status`). Konverteringsrater vises først i US5-dashboardet (G-HQ-DASHBOARD).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.data.models import Inquiry
from app.data.repositories import hq as repo
from app.services.bookings import derive_inquiry_status
from app.services.errors import NotFound, ValidationFailed

COPENHAGEN = ZoneInfo("Europe/Copenhagen")


@dataclass(frozen=True)
class HQTicket:
    member_site_id: uuid.UUID
    ticket_id: uuid.UUID
    state: str
    close_reason: str | None


@dataclass(frozen=True)
class HQBookingView:
    member_site_id: uuid.UUID
    arrival: date
    departure: date
    status: str


@dataclass(frozen=True)
class HQInquiryView:
    id: uuid.UUID
    received_at: datetime
    group_type: str
    people: int
    arrival: date
    departure: date
    outcome: str
    tickets: list[HQTicket]
    booking: HQBookingView | None


@dataclass(frozen=True)
class HQPage:
    items: list[HQInquiryView]
    page: int
    page_size: int
    total: int


def local_day_start(day: date | None) -> datetime | None:
    """Lokal dansk dato → UTC-tidspunkt for midnat (sommer-/vintertid håndteres af tidszonen)."""
    return datetime.combine(day, time.min, tzinfo=COPENHAGEN) if day else None


def _views(db: Session, rows) -> list[HQInquiryView]:
    ids = [r.id for r in rows]
    tickets: dict[uuid.UUID, list[HQTicket]] = {}
    for t in repo.tickets_for(db, ids):
        tickets.setdefault(t.inquiry_id, []).append(HQTicket(t.member_site_id, t.id, t.state, t.close_reason))
    bookings = {b.inquiry_id: HQBookingView(b.member_site_id, b.arrival, b.departure, b.status)
                for b in repo.bookings_for(db, ids)}
    views = []
    for r in rows:
        own = tickets.get(r.id, [])
        status_source = Inquiry(first_confirmed_at=r.first_confirmed_at, outcome_known=r.outcome_known)
        views.append(HQInquiryView(
            id=r.id, received_at=r.received_at, group_type=r.group_type, people=r.people, arrival=r.arrival,
            departure=r.departure, outcome=derive_inquiry_status(status_source, [t.state for t in own]),
            tickets=own, booking=bookings.get(r.id),
        ))
    return views


def list_inquiries(db: Session, received_from: date | None, received_to: date | None, group_type: str | None,
                   page: int, page_size: int) -> HQPage:
    if received_from and received_to and received_to <= received_from:
        raise ValidationFailed("Til-datoen skal være efter fra-datoen", code="date_range_invalid")
    rows, total = repo.list_inquiries(db, local_day_start(received_from), local_day_start(received_to), group_type,
                                      page_size, (page - 1) * page_size)
    return HQPage(_views(db, rows), page, page_size, total)


def get_inquiry(db: Session, inquiry_id: uuid.UUID) -> HQInquiryView:
    row = repo.get_inquiry(db, inquiry_id)
    if row is None:
        raise NotFound("Forespørgslen findes ikke", code="inquiry_not_found")
    return _views(db, [row])[0]
