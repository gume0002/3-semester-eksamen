"""Udfald på en ticket: afslutning uden booking, booking, datoændring og aflysning (US3, FR-013–016).

Medlemmets eget bookingsystem er den officielle registrering. Handlingerne her afspejler den og
kræver derfor, at medlemmet bekræfter den officielle registrering i requestet.

Regler (data-model.md »Ticket- og forespørgselstilstande«):
- Alle ændringer låser forespørgslen først og derefter dens tickets i fast rækkefølge.
- Én booking pr. forespørgsel. Den lukker de øvrige ÅBNE tickets (`booked_elsewhere`) og gemmer
  præcis én afventende bookingbekræftelse – alt i samme transaktion. SMTP sker efter commit.
- Gentaget identisk registrering returnerer den eksisterende booking uden ny bekræftelse.
- `expected_version` afviser forældede ændringer (409). Tilbud og mails ændrer ikke udfald.
- Aflysning genåbner ingen tickets og fjerner ikke `first_confirmed_at` (historisk konvertering).

Det valgfrie `at` bruges kun af fiktive fixtures til historiske udfald; API'et sender aldrig et tidspunkt.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.data.models import Booking, Inquiry, MailMessage, Ticket
from app.data.repositories import bookings as repo
from app.data.repositories import tickets as ticket_repo
from app.services import mail as mail_service
from app.services.errors import Conflict, NotFound, ValidationFailed
from app.services.safe_logging import log_event

logger = logging.getLogger(__name__)

MEMBER_CLOSE_REASONS = ("no_booking", "declined", "customer_withdrew")


@dataclass(frozen=True)
class BookingResult:
    booking: Booking
    ticket: Ticket
    confirmation: MailMessage | None
    created: bool = False


def derive_inquiry_status(inquiry: Inquiry, ticket_states: list[str]) -> str:
    """Forespørgslens samlede status udledes (lagres ikke): converted > unknown > closed > open."""
    if inquiry.first_confirmed_at is not None:
        return "converted"
    if not inquiry.outcome_known:
        return "unknown"
    if ticket_states and all(s == "closed_without_booking" for s in ticket_states):
        return "closed_without_booking"
    return "open"


def _validate_stay(arrival: date, departure: date) -> None:
    if departure <= arrival:
        raise ValidationFailed("Afrejse skal være efter ankomst", code="stay_requires_night")


def _require_official(confirmed: bool) -> None:
    if confirmed is not True:
        raise ValidationFailed("Registrér først ændringen i jeres officielle bookingsystem",
                               code="official_registration_required")


def _lock_own(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID) -> tuple[Inquiry, list[Ticket], Ticket]:
    """Find egen ticket (ellers 404) og lås forespørgsel → tickets i fast rækkefølge."""
    row = ticket_repo.get_for_site(db, site_id, ticket_id)
    if row is None:
        raise NotFound("Gruppeforespørgslen findes ikke", code="ticket_not_found")
    inquiry = repo.lock_inquiry(db, row[0].inquiry_id)
    tickets = repo.lock_tickets(db, inquiry.id)
    ticket = next(t for t in tickets if t.id == ticket_id)
    return inquiry, tickets, ticket


def _check_version(ticket: Ticket, expected_version: int) -> None:
    if ticket.version != expected_version:
        raise Conflict("Gruppeforespørgslen er ændret i mellemtiden. Genindlæs og prøv igen.", code="version_conflict")


def close_without_booking(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, reason: str,
                          expected_version: int, *, at: datetime | None = None) -> Ticket:
    if reason not in MEMBER_CLOSE_REASONS:
        raise ValidationFailed("Ugyldig årsag", code="close_reason_invalid")
    _inquiry, _tickets, ticket = _lock_own(db, site_id, ticket_id)
    if ticket.state != "open":
        raise Conflict("Kun åbne gruppeforespørgsler kan afsluttes", code="ticket_not_open")
    _check_version(ticket, expected_version)
    now = at or datetime.now(timezone.utc)
    ticket.state, ticket.close_reason, ticket.closed_at = "closed_without_booking", reason, now
    ticket.version += 1
    db.commit()
    log_event(logger, "ticket_closed", ticket_id=ticket.id, close_reason_code=reason)
    return ticket


def register_booking(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, arrival: date, departure: date,
                     official_confirmed: bool, expected_version: int, *,
                     at: datetime | None = None) -> BookingResult:
    _require_official(official_confirmed)
    _validate_stay(arrival, departure)
    inquiry, tickets, ticket = _lock_own(db, site_id, ticket_id)

    existing = repo.lock_booking_for_inquiry(db, inquiry.id)
    if existing is not None:
        same = (existing.ticket_id == ticket.id and existing.status == "confirmed"
                and (existing.arrival, existing.departure) == (arrival, departure))
        if same:  # identisk gentagelse: samme booking, ingen ny bekræftelse (før versionskontrol)
            db.rollback()
            return BookingResult(existing, ticket, repo.confirmation_for(db, existing.id), created=False)
        raise Conflict("Forespørgslen er allerede booket", code="booking_exists")
    if ticket.state != "open":
        raise Conflict("Kun åbne gruppeforespørgsler kan bookes", code="ticket_not_open")
    _check_version(ticket, expected_version)

    now = at or datetime.now(timezone.utc)
    booking = Booking(
        inquiry_id=inquiry.id, ticket_id=ticket.id, member_site_id=site_id, arrival=arrival, departure=departure,
        status="confirmed", confirmed_at=now, updated_at=now, official_registration_acknowledged=True,
    )
    db.add(booking)
    ticket.state = "booked"
    ticket.version += 1
    if inquiry.first_confirmed_at is None:
        inquiry.first_confirmed_at = now
    closed = 0
    for sister in tickets:
        if sister.id != ticket.id and sister.state == "open":
            sister.state, sister.close_reason, sister.closed_at = "closed_without_booking", "booked_elsewhere", now
            sister.version += 1
            closed += 1
    db.flush()
    confirmation = mail_service.create_booking_confirmation(db, ticket, booking)
    try:
        db.commit()
    except IntegrityError:  # sidste sikkerhedsnet: unikhed på forespørgsel/ticket
        db.rollback()
        raise Conflict("Forespørgslen er allerede booket", code="booking_exists") from None
    log_event(logger, "booking_registered", booking_id=booking.id, ticket_id=ticket.id, count=closed)
    return BookingResult(booking, ticket, confirmation, created=True)


def _lock_own_booking(db: Session, site_id: uuid.UUID, booking_id: uuid.UUID):
    found = repo.get_for_site(db, site_id, booking_id)
    if found is None:
        raise NotFound("Bookingen findes ikke", code="booking_not_found")
    inquiry, _tickets, ticket = _lock_own(db, site_id, found.ticket_id)
    booking = repo.lock_booking_for_inquiry(db, inquiry.id)
    return booking, ticket


def update_dates(db: Session, site_id: uuid.UUID, booking_id: uuid.UUID, arrival: date, departure: date,
                 official_confirmed: bool, expected_version: int) -> BookingResult:
    _require_official(official_confirmed)
    _validate_stay(arrival, departure)
    booking, ticket = _lock_own_booking(db, site_id, booking_id)
    if booking.status != "confirmed":
        raise Conflict("En aflyst booking kan ikke ændres", code="booking_cancelled")
    _check_version(ticket, expected_version)
    booking.arrival, booking.departure = arrival, departure
    booking.updated_at = datetime.now(timezone.utc)
    ticket.version += 1
    mail_service.mark_confirmation_stale_if_unsent(db, booking.id)
    db.commit()
    log_event(logger, "booking_dates_changed", booking_id=booking.id, ticket_id=ticket.id)
    return BookingResult(booking, ticket, repo.confirmation_for(db, booking.id))


def cancel(db: Session, site_id: uuid.UUID, booking_id: uuid.UUID, official_confirmed: bool,
           expected_version: int, *, at: datetime | None = None) -> BookingResult:
    _require_official(official_confirmed)
    booking, ticket = _lock_own_booking(db, site_id, booking_id)
    if booking.status != "confirmed":
        raise Conflict("Bookingen er allerede aflyst", code="booking_cancelled")
    _check_version(ticket, expected_version)
    now = at or datetime.now(timezone.utc)
    booking.status, booking.cancelled_at, booking.updated_at = "cancelled", now, now
    ticket.state = "cancelled"
    ticket.version += 1
    # Søstertickets forbliver lukkede, og first_confirmed_at bevares (historisk konvertering).
    mail_service.mark_confirmation_stale_if_unsent(db, booking.id)
    db.commit()
    log_event(logger, "booking_cancelled", booking_id=booking.id, ticket_id=ticket.id)
    return BookingResult(booking, ticket, repo.confirmation_for(db, booking.id))


def booking_view(db: Session, booking: Booking) -> BookingResult:
    return BookingResult(booking, db.get(Ticket, booking.ticket_id), repo.confirmation_for(db, booking.id))
