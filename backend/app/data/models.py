"""SQLAlchemy-modeller. Følger specs/001-danhostel-gruppeforespoergsler/data-model.md.

Modellerne er adskilt fra API-skemaerne (app/api/schemas), så hele DB-objekter
aldrig serialiseres direkte til klienten.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


ROLES = ("member", "head_office")
GROUP_TYPES = ("lejrskole", "sport", "gruppe", "moede_og_kursus")
TICKET_STATES = ("open", "booked", "closed_without_booking", "cancelled")
MAIL_KINDS = ("form_notification", "offer", "rejection", "dialogue", "booking_confirmation", "customer_reply")
MAIL_DIRECTIONS = ("outbound", "inbound")
MAIL_STATUSES = ("draft", "pending", "sending", "sent", "failed", "unknown", "received")
SEND_RESULTS = ("sent", "failed", "unknown")
BOOKING_STATUSES = ("confirmed", "cancelled")
CLOSE_REASONS = ("no_booking", "declined", "customer_withdrew", "booked_elsewhere")
RECEIPT_RESULTS = ("linked", "own_notification", "unmatched", "conflict", "unsupported")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


# --- Foundational: steder, konti og sessioner -------------------------------------------


class MemberSite(Base):
    __tablename__ = "member_sites"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Fiktiv testpostkasse i GreenMail. Ikke et login-ID.
    mailbox_address: Mapped[str] = mapped_column(String(254), unique=True)


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(_in("role", ROLES), name="role_valid"),
        CheckConstraint(
            "(role = 'member' AND member_site_id IS NOT NULL) "
            "OR (role = 'head_office' AND member_site_id IS NULL)",
            name="role_matches_site",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    login_normalized: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    # Unik: én medlemskonto pr. sted (NULL for hovedkontoret er tilladt flere gange i PostgreSQL).
    member_site_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("member_sites.id"), unique=True, nullable=True
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuthSession(Base):
    """Login-session. Kun hash af sessions-ID gemmes; rå værdi findes kun i cookien."""

    __tablename__ = "sessions"

    id_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), index=True)
    csrf_token_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --- US1: formular, forespørgsel og tickets ---------------------------------------------


class FormSubmission(Base):
    """Den oprindelige, validerede indsendelse (persondata, selvom den er JSON)."""

    __tablename__ = "form_submissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    idempotency_key: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    payload: Mapped[dict] = mapped_column(JSONB)
    customer_email: Mapped[str] = mapped_column(String(254))


class Inquiry(Base):
    __tablename__ = "inquiries"
    __table_args__ = (
        CheckConstraint(_in("group_type", GROUP_TYPES), name="group_type_valid"),
        CheckConstraint("people >= 1", name="people_min"),
        CheckConstraint("men >= 0 AND women >= 0 AND group_leaders >= 0", name="counts_non_negative"),
        CheckConstraint("group_leaders <= people", name="leaders_within_people"),
        CheckConstraint("men + women <= people", name="genders_within_people"),
        CheckConstraint("departure > arrival", name="stay_has_night"),
        CheckConstraint(
            "(alternative_arrival IS NULL AND alternative_departure IS NULL) OR "
            "(alternative_arrival IS NOT NULL AND alternative_departure IS NOT NULL "
            "AND alternative_departure > alternative_arrival)",
            name="alternative_pair_valid",
        ),
        Index("ix_inquiries_received_group", "received_at", "group_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("form_submissions.id"), unique=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    group_type: Mapped[str] = mapped_column(String(30))
    group_name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(String(300))
    postal_code: Mapped[str] = mapped_column(String(20))
    city: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(50))
    leader_name: Mapped[str] = mapped_column(String(200))
    leader_mobile: Mapped[str] = mapped_column(String(50))
    leader_email: Mapped[str] = mapped_column(String(254))
    people: Mapped[int] = mapped_column(Integer)
    men: Mapped[int] = mapped_column(Integer)
    women: Mapped[int] = mapped_column(Integer)
    group_leaders: Mapped[int] = mapped_column(Integer)
    arrival: Mapped[date] = mapped_column(Date)
    departure: Mapped[date] = mapped_column(Date)
    catering: Mapped[str] = mapped_column(String(1000))
    alternative_arrival: Mapped[date | None] = mapped_column(Date, nullable=True)
    alternative_departure: Mapped[date | None] = mapped_column(Date, nullable=True)
    ean: Mapped[str | None] = mapped_column(String(30), nullable=True)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_known: Mapped[bool] = mapped_column(Boolean, default=True)


class Ticket(Base):
    """Ét medlemssteds sag for en bestemt forespørgsel."""

    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("inquiry_id", "member_site_id", name="uq_ticket_inquiry_site"),
        # Mål for bookingens sammensatte fremmednøgle: ticket, forespørgsel og sted skal passe sammen.
        UniqueConstraint("id", "inquiry_id", "member_site_id", name="uq_ticket_identity"),
        CheckConstraint(_in("state", TICKET_STATES), name="state_valid"),
        CheckConstraint(f"close_reason IS NULL OR {_in('close_reason', CLOSE_REASONS)}", name="close_reason_valid"),
        Index("ix_tickets_site_state_created", "member_site_id", "state", "created_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Læsbar, unik reference, fx DH-000042. Dannes af databasen (sekvens i migration 0001).
    reference: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        server_default=text("'DH-' || lpad(nextval('ticket_reference_seq')::text, 6, '0')"),
    )
    inquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inquiries.id"), index=True)
    member_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member_sites.id"))
    state: Mapped[str] = mapped_column(String(30), default="open")
    close_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    version: Mapped[int] = mapped_column(Integer, default=1)


# --- US3: booking -----------------------------------------------------------------------


class Booking(Base):
    """Den registrerede, officielt bekræftede booking for en forespørgsel (én vinder pr. forespørgsel).

    Medlemmets eget bookingsystem er den officielle registrering; her afspejles den. En aflysning
    frigiver ikke unikheden: forespørgslen forbliver historisk konverteret.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint(_in("status", BOOKING_STATUSES), name="status_valid"),
        CheckConstraint("departure > arrival", name="stay_has_night"),
        CheckConstraint("official_registration_acknowledged", name="official_registration_required"),
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL)", name="cancelled_at_matches_status"
        ),
        # Ticket, forespørgsel og sted skal stemme sammen (sammensat reference til tickets).
        ForeignKeyConstraint(
            ["ticket_id", "inquiry_id", "member_site_id"],
            ["tickets.id", "tickets.inquiry_id", "tickets.member_site_id"],
            name="fk_booking_ticket_identity",
        ),
        Index("ix_bookings_site_dates", "member_site_id", "arrival", "departure"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    inquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inquiries.id"), unique=True)
    ticket_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    member_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member_sites.id"))
    arrival: Mapped[date] = mapped_column(Date)
    departure: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="confirmed")
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    official_registration_acknowledged: Mapped[bool] = mapped_column(Boolean)


# --- Mail (formularmail i US1; dialog i US2) -------------------------------------------


class MailMessage(Base):
    __tablename__ = "mail_messages"
    __table_args__ = (
        CheckConstraint(_in("kind", MAIL_KINDS), name="kind_valid"),
        CheckConstraint(_in("direction", MAIL_DIRECTIONS), name="direction_valid"),
        CheckConstraint(_in("status", MAIL_STATUSES), name="status_valid"),
        Index("ix_mail_ticket_created", "ticket_id", "created_at", "id"),
        # Egne Message-ID'er er globalt unikke. Indgående dubletter håndteres via MailboxReceipt.
        # Højst én bookingbekræftelse pr. ticket (gentaget bookingkald skaber ikke en ny).
        Index(
            "uq_mail_booking_confirmation",
            "ticket_id",
            unique=True,
            postgresql_where=text("kind = 'booking_confirmation'"),
        ),
        Index(
            "uq_mail_outbound_message_id",
            "internet_message_id",
            unique=True,
            postgresql_where=text("direction = 'outbound'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tickets.id"))
    submission_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("form_submissions.id"), nullable=True
    )
    # Bookingbekræftelse: hvilken booking og hvilke datoer beskeden vedrører (uforanderligt snapshot).
    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bookings.id"), nullable=True)
    booking_arrival: Mapped[date | None] = mapped_column(Date, nullable=True)
    booking_departure: Mapped[date | None] = mapped_column(Date, nullable=True)
    kind: Mapped[str] = mapped_column(String(30))
    direction: Mapped[str] = mapped_column(String(10))
    internet_message_id: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)
    from_address: Mapped[str] = mapped_column(String(254))
    to_address: Mapped[str] = mapped_column(String(254))
    reply_to: Mapped[str | None] = mapped_column(String(254), nullable=True)
    subject: Mapped[str] = mapped_column(Text)
    text_body: Mapped[str] = mapped_column(Text)
    raw_mime: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)


class SendAttempt(Base):
    """Append-only log over afsendelsesforsøg. Højst ét aktivt (uafsluttet) pr. besked."""

    __tablename__ = "send_attempts"
    __table_args__ = (
        Index(
            "uq_send_attempt_active",
            "mail_message_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        CheckConstraint(f"result IS NULL OR {_in('result', SEND_RESULTS)}", name="result_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    mail_message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mail_messages.id"), index=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[str | None] = mapped_column(String(10), nullable=True)
    transport_error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)


# --- US2: indgående mails og demokalender ----------------------------------------------


class MailboxReceipt(Base):
    """Teknisk kvittering for én behandlet mail i en medlemsindbakke (mailbox, UIDVALIDITY, UID).

    Kvitteringen og en eventuelt tilknyttet MailMessage gemmes i samme transaktion. Et uafklaret
    match bliver kun en kvittering med årsagskode; mailen ligger fortsat i testpostkassen.
    """

    __tablename__ = "mailbox_receipts"
    __table_args__ = (
        UniqueConstraint("mailbox", "uidvalidity", "uid", name="uq_receipt_imap_identity"),
        CheckConstraint(_in("result", RECEIPT_RESULTS), name="result_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    member_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member_sites.id"), index=True)
    mailbox: Mapped[str] = mapped_column(String(254))
    uidvalidity: Mapped[int] = mapped_column(BigInteger)
    uid: Mapped[int] = mapped_column(BigInteger)
    internet_message_id: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[str] = mapped_column(String(20))
    reason_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    mail_message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("mail_messages.id"), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DemoCalendarConnection(Base):
    """Medlemsstedets tilslutning til den interne, fiktive demokalender (ingen rigtig integration).

    snapshot indeholder fiktive begivenheder, frie senge pr. nat og dækningsperioden.
    """

    __tablename__ = "demo_calendar_connections"

    member_site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member_sites.id"), primary_key=True)
    connected: Mapped[bool] = mapped_column(Boolean, default=True)
    snapshot_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    source_error: Mapped[str | None] = mapped_column(String(60), nullable=True)
