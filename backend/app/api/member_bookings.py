"""Medlemmets udfald på egne tickets: afslut uden booking, booking, datoændring og aflysning (FR-013–016).

Officielle ændringer skal allerede være registreret i stedets bookingsystem og bekræftes i requestet.
`expected_version` (ticketens version) afviser forældede ændringer med 409. Kun ticketens medlem
kan udføre handlingerne; et andet sted får 404 og hovedkontoret 403.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Response

from app.api.dependencies import CsrfActor, DbSession, MemberActor
from app.api.member_tickets import ERRORS, NOT_FOUND, booking_out, ticket_detail
from app.api.schemas.common import ErrorOut
from app.api.schemas.member import Booking, BookingCancel, BookingCreate, BookingUpdate, CloseTicket, TicketDetail
from app.services import bookings as booking_service

router = APIRouter(prefix="/api/member", tags=["member"])

CONFLICT = {409: {"model": ErrorOut, "description": "Versions-/tilstandskonflikt, eller forespørgslen er allerede booket"}}


@router.post("/tickets/{ticket_id}/close", response_model=TicketDetail, responses={**ERRORS, **NOT_FOUND, **CONFLICT},
             summary="Afslut åben ticket uden booking")
def close_without_booking(ticket_id: uuid.UUID, body: CloseTicket, actor: MemberActor, _: CsrfActor,
                          db: DbSession) -> TicketDetail:
    booking_service.close_without_booking(db, actor.member_site_id, ticket_id, body.reason, body.expected_version)
    return ticket_detail(db, actor.member_site_id, ticket_id)


@router.put(
    "/tickets/{ticket_id}/booking", status_code=201, response_model=Booking,
    responses={**ERRORS, **NOT_FOUND, **CONFLICT,
               200: {"model": Booking, "description": "Samme aktive booking findes allerede; ingen ny bekræftelse"}},
    summary="Registrér allerede officielt bekræftet booking",
    description="Gemmer booking, lukning af søstertickets og én afventende bekræftelse atomisk. Mailen sendes "
                "efter commit. Identisk gentagelse returnerer den eksisterende booking (200).",
)
def register_booking(ticket_id: uuid.UUID, body: BookingCreate, response: Response, actor: MemberActor,
                     _: CsrfActor, db: DbSession) -> Booking:
    result = booking_service.register_booking(db, actor.member_site_id, ticket_id, body.arrival, body.departure,
                                              body.official_registration_confirmed, body.expected_version)
    if not result.created:
        response.status_code = 200
    return booking_out(result)


@router.patch("/bookings/{booking_id}", response_model=Booking, responses={**ERRORS, **NOT_FOUND, **CONFLICT},
              summary="Afspejl officiel ændring i egne bookingdatoer")
def update_booking_dates(booking_id: uuid.UUID, body: BookingUpdate, actor: MemberActor, _: CsrfActor,
                         db: DbSession) -> Booking:
    return booking_out(booking_service.update_dates(db, actor.member_site_id, booking_id, body.arrival,
                                                    body.departure, body.official_registration_confirmed,
                                                    body.expected_version))


@router.post("/bookings/{booking_id}/cancel", response_model=Booking, responses={**ERRORS, **NOT_FOUND, **CONFLICT},
             summary="Afspejl officiel aflysning; bevar historisk konvertering")
def cancel_booking(booking_id: uuid.UUID, body: BookingCancel, actor: MemberActor, _: CsrfActor,
                   db: DbSession) -> Booking:
    return booking_out(booking_service.cancel(db, actor.member_site_id, booking_id,
                                              body.official_registration_confirmed, body.expected_version))
