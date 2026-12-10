"""Skemaer for medlemmets tickets, mails og kalender. Navnene følger contracts/openapi.json.

Svarene bygges felt for felt i API-laget; ORM-objekter serialiseres aldrig direkte, og rå MIME
indgår aldrig i et svar.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_serializer

from app.api.schemas.common import StrictModel
from app.api.schemas.inquiries import GroupType

TicketState = Literal["open", "booked", "closed_without_booking", "cancelled"]
MailStatus = Literal["draft", "pending", "sending", "sent", "failed", "unknown", "received"]
MessageKind = Literal["form_notification", "offer", "rejection", "dialogue", "booking_confirmation"]


class TicketSummary(StrictModel):
    id: uuid.UUID
    reference: str = Field(max_length=50)
    state: TicketState
    version: int = Field(ge=1)
    received_at: datetime
    group_type: GroupType
    group_name: str = Field(max_length=200)
    people: int = Field(ge=1)
    arrival: date
    departure: date
    source_mail_status: MailStatus
    offer_sent: bool = Field(description="Mindst ét tilbud er sendt (SMTP-accept). Kun til medlemmets visning "
                                         "(»Ny«/»Sendt tilbud«); ændrer ikke ticketens tilstand.")


class TicketList(StrictModel):
    items: list[TicketSummary]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class MemberInquiry(StrictModel):
    id: uuid.UUID
    received_at: datetime
    group_type: GroupType
    group_name: str
    address: str
    postal_code: str
    city: str
    country: str
    phone: str
    leader_name: str
    leader_mobile: str
    leader_email: str
    people: int
    men: int
    women: int
    group_leaders: int
    arrival: date
    departure: date
    catering: str
    alternative_arrival: date | None = None
    alternative_departure: date | None = None
    ean: str | None = None
    comments: str | None = None

    @model_serializer(mode="wrap")
    def _omit_empty_optionals(self, handler):
        # Valgfrie felter udelades, når de ikke er angivet (kontrakten har dem ikke som null).
        data = handler(self)
        for key in ("alternative_arrival", "alternative_departure", "ean", "comments"):
            if data.get(key) is None:
                data.pop(key, None)
        return data


class Booking(StrictModel):
    """Registreret booking (US3). Indtil da er TicketDetail.booking altid null."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    inquiry_id: uuid.UUID
    member_site_id: uuid.UUID
    arrival: date
    departure: date
    status: Literal["confirmed", "cancelled"]
    confirmed_at: datetime
    cancelled_at: datetime | None
    ticket_version: int = Field(ge=1)
    confirmation_mail_status: MailStatus


class TicketDetail(StrictModel):
    id: uuid.UUID
    reference: str = Field(max_length=50)
    state: TicketState
    version: int = Field(ge=1)
    inquiry: MemberInquiry
    source_mail_status: MailStatus
    offer_sent: bool
    booking: Booking | None


class Message(StrictModel):
    """Udgående requestgrænser er 200/32000 tegn. Indgående svar kan være længere."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    kind: MessageKind
    direction: Literal["incoming", "outgoing"]
    subject: str = Field(max_length=1_048_576)
    text_body: str = Field(max_length=1_048_576)
    from_address: str = Field(max_length=254)
    to_address: str = Field(max_length=254)
    status: MailStatus
    created_at: datetime
    accepted_at: datetime | None
    error_code: str | None = Field(max_length=60)


class MessageList(StrictModel):
    items: list[Message]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


Subject = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(min_length=1, max_length=32_000)]


class MessageDraft(StrictModel):
    """Kun type, emne og tekst. Modtager og afsender bestemmes af ticketen og konfigurationen."""

    kind: Literal["offer", "rejection", "dialogue"]
    subject: Subject
    text_body: Body


class MessageEdit(StrictModel):
    subject: Subject
    text_body: Body


class CalendarConnection(StrictModel):
    connected: bool
    is_demo: Literal[True]
    snapshot_at: datetime | None
    valid_until: datetime | None
    source_error: str | None = Field(max_length=60)


class CalendarEvent(StrictModel):
    id: str = Field(max_length=100)
    source: Literal["requested_period", "alternative_period", "own_booking", "demo_calendar"]
    title: str = Field(max_length=200)
    arrival: date
    departure: date
    is_demo: bool


class Availability(StrictModel):
    period: Literal["primary", "alternative"]
    arrival: date
    departure: date
    state: Literal["sufficient", "insufficient", "unknown"]
    reason: Literal[
        "enough_each_night", "known_shortage", "not_connected", "missing_coverage",
        "expired", "source_error", "no_capacity_data",
    ]
    is_demo: bool
    snapshot_at: datetime | None
    valid_until: datetime | None


class Calendar(StrictModel):
    connection: CalendarConnection
    events: list[CalendarEvent]
    availability: list[Availability]


# --- US3: udfald ---------------------------------------------------------------------------


class CloseTicket(StrictModel):
    expected_version: int = Field(ge=1)
    reason: Literal["no_booking", "declined", "customer_withdrew"]


class BookingCreate(StrictModel):
    """Registrér en booking, der ALLEREDE er bekræftet i stedets officielle bookingsystem."""

    arrival: date
    departure: date
    official_registration_confirmed: Literal[True]
    expected_version: int = Field(ge=1)


class BookingUpdate(StrictModel):
    """Afspejl en datoændring, der allerede er registreret i det officielle bookingsystem."""

    arrival: date
    departure: date
    official_registration_confirmed: Literal[True]
    expected_version: int = Field(ge=1)


class BookingCancel(StrictModel):
    """Afspejl en aflysning, der allerede er registreret i det officielle bookingsystem."""

    official_registration_confirmed: Literal[True]
    expected_version: int = Field(ge=1)
