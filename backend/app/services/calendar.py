"""Medlemskalender og vejledende kapacitet (US2, FR-008–009, FR-017).

Regler (data-model.md, »Kalender og vejledende kapacitet«):
- Opholdet er nætterne i [ankomst, afrejse).
- `sufficient` kræver gyldigt snapshot og nok frie senge hver eneste nat.
- En kendt nat med for få senge giver `insufficient`.
- Alt andet er `unknown` med årsag: ingen tilslutning, kildefejl, udløbet snapshot,
  manglende dækning eller ingen kapacitetsdata. En tom kalender er aldrig »ledig«.
- Almindelige begivenheder indgår ikke i sengetallet, og appens egne bookinger trækkes
  ikke fra kildens tal (det ville kunne dobbeltfratrække).
Kun medlemmet ser sin egen kalender; hovedkontoret har ingen kalender.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.data.models import DemoCalendarConnection
from app.data.repositories import bookings as booking_repo
from app.data.repositories import tickets as ticket_repo
from app.integrations.demo_calendar import CalendarSourceError
from app.services import tickets as ticket_service
from app.services.errors import Conflict, ValidationFailed

SNAPSHOT_VALIDITY = timedelta(minutes=5)  # teknisk demoværdi fra planen
MAX_RANGE_DAYS = 400


@dataclass(frozen=True)
class Assessment:
    period: str
    arrival: date
    departure: date
    state: str
    reason: str
    snapshot_at: datetime | None
    valid_until: datetime | None


@dataclass(frozen=True)
class CalendarEvent:
    id: str
    source: str
    title: str
    arrival: date
    departure: date
    is_demo: bool


@dataclass(frozen=True)
class CalendarView:
    connection: DemoCalendarConnection | None
    events: list[CalendarEvent]
    availability: list[Assessment]


def assess(
    connection: DemoCalendarConnection | None, period: str, arrival: date, departure: date, people: int, now: datetime
) -> Assessment:
    def result(state: str, reason: str) -> Assessment:
        snap_at = connection.snapshot_at if connection else None
        valid = connection.valid_until if connection else None
        return Assessment(period, arrival, departure, state, reason, snap_at, valid)

    if connection is None or not connection.connected:
        return result("unknown", "not_connected")
    if connection.source_error:
        return result("unknown", "source_error")
    if connection.snapshot is None or connection.valid_until is None or now >= connection.valid_until:
        return result("unknown", "expired")
    free_beds: dict = connection.snapshot.get("free_beds") or {}
    if not free_beds:
        return result("unknown", "no_capacity_data")

    nights = [arrival + timedelta(days=i) for i in range((departure - arrival).days)]
    known = [free_beds.get(n.isoformat()) for n in nights]
    if any(beds is not None and beds < people for beds in known):
        return result("insufficient", "known_shortage")
    if any(beds is None for beds in known):
        return result("unknown", "missing_coverage")
    return result("sufficient", "enough_each_night")


def _get(db: Session, site_id: uuid.UUID) -> DemoCalendarConnection | None:
    return db.get(DemoCalendarConnection, site_id)


def _refresh(connection: DemoCalendarConnection, source, now: datetime) -> None:
    try:
        snapshot = source.fetch(connection.member_site_id, now.date())
    except CalendarSourceError as exc:
        # Gammel kilde må ikke fremstå som frisk: fejlen markeres, og vurderingen bliver ukendt.
        connection.source_error = exc.code
        return
    connection.snapshot = snapshot
    connection.snapshot_at = now
    connection.valid_until = now + SNAPSHOT_VALIDITY
    connection.source_error = None


def connect(db: Session, site_id: uuid.UUID, source, now: datetime | None = None) -> DemoCalendarConnection:
    now = now or datetime.now(timezone.utc)
    connection = _get(db, site_id) or DemoCalendarConnection(member_site_id=site_id)
    connection.connected = True
    db.add(connection)
    _refresh(connection, source, now)
    db.commit()
    return connection


def disconnect(db: Session, site_id: uuid.UUID) -> None:
    connection = _get(db, site_id)
    if connection is not None:
        connection.connected = False
        connection.snapshot = None
        connection.snapshot_at = None
        connection.valid_until = None
        connection.source_error = None
        db.commit()


def refresh(db: Session, site_id: uuid.UUID, source, now: datetime | None = None) -> DemoCalendarConnection:
    connection = _get(db, site_id)
    if connection is None or not connection.connected:
        raise Conflict("Demokalenderen er ikke tilsluttet", code="calendar_not_connected")
    _refresh(connection, source, now or datetime.now(timezone.utc))
    db.commit()
    return connection


def _overlaps(arrival: date, departure: date, start: date, end: date) -> bool:
    return arrival < end and departure > start


def get_calendar(
    db: Session,
    site_id: uuid.UUID,
    start: date,
    end: date,
    ticket_id: uuid.UUID | None,
    source,
    now: datetime | None = None,
) -> CalendarView:
    if end <= start or (end - start).days > MAX_RANGE_DAYS:
        raise ValidationFailed("Ugyldigt datointerval", code="calendar_range_invalid")
    now = now or datetime.now(timezone.utc)
    ticket_view = ticket_service.get_own(db, site_id, ticket_id) if ticket_id else None

    connection = _get(db, site_id)
    if connection is not None and connection.connected:
        _refresh(connection, source, now)  # tilsluttet kilde genhentes ved åbning
        db.commit()

    events: list[CalendarEvent] = []
    if ticket_view:
        periods = [(ticket_view.ticket, ticket_view.inquiry)]
    else:
        periods = ticket_repo.open_periods_for_site(db, site_id, start, end)
    for ticket, inquiry in periods:
        if _overlaps(inquiry.arrival, inquiry.departure, start, end):
            events.append(CalendarEvent(f"req-{ticket.id}", "requested_period",
                                        f"{ticket.reference}: ønsket periode, {inquiry.people} pers.",
                                        inquiry.arrival, inquiry.departure, False))
        alt_a, alt_d = inquiry.alternative_arrival, inquiry.alternative_departure
        if alt_a and alt_d and _overlaps(alt_a, alt_d, start, end):
            events.append(CalendarEvent(f"alt-{ticket.id}", "alternative_period",
                                        f"{ticket.reference}: alternativ periode, {inquiry.people} pers.",
                                        alt_a, alt_d, False))
    # Egne registrerede gruppebookinger. Aflyste vises ikke. De er ikke en komplet kopi af stedets
    # officielle bookinger og trækkes derfor ikke fra demokildens frie senge.
    for booking, ticket in booking_repo.confirmed_for_site(db, site_id, start, end):
        events.append(CalendarEvent(f"booking-{booking.id}", "own_booking", f"{ticket.reference}: booket gruppe",
                                    booking.arrival, booking.departure, False))

    if connection is not None and connection.connected and connection.snapshot:
        for e in connection.snapshot.get("events", []):
            arrival, departure = date.fromisoformat(e["arrival"]), date.fromisoformat(e["departure"])
            if _overlaps(arrival, departure, start, end):
                events.append(CalendarEvent(e["id"], "demo_calendar", e["title"], arrival, departure, True))

    availability: list[Assessment] = []
    if ticket_view:
        inquiry = ticket_view.inquiry
        availability.append(assess(connection, "primary", inquiry.arrival, inquiry.departure, inquiry.people, now))
        if inquiry.alternative_arrival and inquiry.alternative_departure:
            availability.append(assess(connection, "alternative", inquiry.alternative_arrival,
                                       inquiry.alternative_departure, inquiry.people, now))
    return CalendarView(connection, events, availability)
