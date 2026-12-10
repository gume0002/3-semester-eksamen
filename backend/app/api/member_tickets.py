"""Medlemmets egne tickets og mailhistorik (FR-007, FR-019–020).

Medlemsstedet kommer fra sessionen. En anden medlems ticket giver 404; hovedkontoret får 403.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.dependencies import DbSession, MemberActor
from app.api.schemas.common import ErrorOut
from app.api.schemas.member import (
    Booking,
    MemberInquiry,
    Message,
    MessageList,
    TicketDetail,
    TicketList,
    TicketSummary,
)
from app.data.models import MailMessage
from app.services import bookings as booking_service
from app.services import tickets as ticket_service

router = APIRouter(prefix="/api/member/tickets", tags=["member"])

ERRORS = {401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut}, 429: {"model": ErrorOut}}
NOT_FOUND = {404: {"model": ErrorOut, "description": "Findes ikke eller tilhører et andet medlemssted"}}

Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]

INQUIRY_FIELDS = [f for f in MemberInquiry.model_fields if f not in ("id",)]


def booking_out(result: booking_service.BookingResult) -> Booking:
    b = result.booking
    return Booking(
        id=b.id, ticket_id=b.ticket_id, inquiry_id=b.inquiry_id, member_site_id=b.member_site_id,
        arrival=b.arrival, departure=b.departure, status=b.status, confirmed_at=b.confirmed_at,
        cancelled_at=b.cancelled_at, ticket_version=result.ticket.version,
        confirmation_mail_status=result.confirmation.status if result.confirmation else "pending",
    )


def ticket_detail(db, site_id, ticket_id) -> TicketDetail:
    v = ticket_service.get_own(db, site_id, ticket_id)
    inquiry = MemberInquiry(id=v.inquiry.id, **{f: getattr(v.inquiry, f) for f in INQUIRY_FIELDS})
    booking = ticket_service.booking_for(db, v.ticket.id)
    return TicketDetail(
        id=v.ticket.id, reference=v.ticket.reference, state=v.ticket.state, version=v.ticket.version,
        inquiry=inquiry, source_mail_status=v.source_mail_status, offer_sent=v.offer_sent,
        booking=booking_out(booking_service.booking_view(db, booking)) if booking else None,
    )


def message_out(m: MailMessage) -> Message:
    # Indgående kundesvar vises som dialog; rå MIME og headers sendes aldrig til klienten.
    return Message(
        id=m.id,
        ticket_id=m.ticket_id,
        kind="dialogue" if m.kind == "customer_reply" else m.kind,
        direction="incoming" if m.direction == "inbound" else "outgoing",
        subject=m.subject,
        text_body=m.text_body,
        from_address=m.from_address,
        to_address=m.to_address,
        status=m.status,
        created_at=m.created_at,
        accepted_at=m.accepted_at,
        error_code=m.error_code,
    )


@router.get("", response_model=TicketList, responses=ERRORS, summary="Sideopdelt liste over egne tickets")
def list_own_tickets(
    actor: MemberActor,
    db: DbSession,
    page: Page = 1,
    page_size: PageSize = 50,
    state: Literal["open", "booked", "closed_without_booking", "cancelled"] | None = None,
    offer_sent: Annotated[bool | None, Query(description="Filtrér på om der er sendt tilbud (fx state=open&offer_sent=false = »Ny«)")] = None,
) -> TicketList:
    result = ticket_service.list_own(db, actor.member_site_id, state, page, page_size, offer_sent)
    return TicketList(
        items=[
            TicketSummary(
                id=v.ticket.id, reference=v.ticket.reference, state=v.ticket.state, version=v.ticket.version,
                received_at=v.inquiry.received_at, group_type=v.inquiry.group_type, group_name=v.inquiry.group_name,
                people=v.inquiry.people, arrival=v.inquiry.arrival, departure=v.inquiry.departure,
                source_mail_status=v.source_mail_status, offer_sent=v.offer_sent,
            )
            for v in result.items
        ],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
    )


@router.get("/{ticket_id}", response_model=TicketDetail, responses={**ERRORS, **NOT_FOUND},
            summary="Egen ticket med validerede formularoplysninger")
def get_own_ticket(ticket_id: uuid.UUID, actor: MemberActor, db: DbSession) -> TicketDetail:
    return ticket_detail(db, actor.member_site_id, ticket_id)


@router.get("/{ticket_id}/messages", response_model=MessageList, responses={**ERRORS, **NOT_FOUND},
            summary="Sideopdelt egen mailhistorik; ingen rå MIME")
def list_own_messages(
    ticket_id: uuid.UUID, actor: MemberActor, db: DbSession, page: Page = 1, page_size: PageSize = 50
) -> MessageList:
    result = ticket_service.list_own_messages(db, actor.member_site_id, ticket_id, page, page_size)
    return MessageList(items=[message_out(m) for m in result.items], page=result.page,
                       page_size=result.page_size, total=result.total)
