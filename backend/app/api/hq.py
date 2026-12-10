"""Hovedkontorets endpoints (US4). Kun en hovedkontorsession har adgang; medlemmer får 403.

Svarene bygges felt for felt fra dataminimerede skemaer: ingen mails, tilbud, kontaktfelter eller kalender.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import DbSession, HeadOfficeActor
from app.api.member_tickets import ERRORS, NOT_FOUND
from app.api.schemas.hq import HQBooking, HQInquiry, HQInquiryList, HQTicketStatus
from app.api.schemas.inquiries import GroupType
from app.services import hq as hq_service

router = APIRouter(prefix="/api/hq", tags=["head_office"])


def inquiry_out(v: hq_service.HQInquiryView) -> HQInquiry:
    return HQInquiry(
        id=v.id, received_at=v.received_at, group_type=v.group_type, people=v.people, arrival=v.arrival,
        departure=v.departure, outcome=v.outcome,
        tickets=[HQTicketStatus(member_site_id=t.member_site_id, ticket_id=t.ticket_id, state=t.state,
                                close_reason=t.close_reason) for t in v.tickets],
        booking=HQBooking(member_site_id=v.booking.member_site_id, arrival=v.booking.arrival,
                          departure=v.booking.departure, status=v.booking.status) if v.booking else None,
    )


@router.get("/inquiries", response_model=HQInquiryList, responses=ERRORS,
            summary="Forespørgsler og udfald på tværs, uden mail-/tilbudsindhold")
def list_hq_inquiries(
    actor: HeadOfficeActor,
    db: DbSession,
    received_from: Annotated[date | None, Query(description="Inklusiv lokal dato, Europe/Copenhagen")] = None,
    received_to: Annotated[date | None, Query(description="Eksklusiv lokal dato, Europe/Copenhagen")] = None,
    group_type: GroupType | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> HQInquiryList:
    result = hq_service.list_inquiries(db, received_from, received_to, group_type, page, page_size)
    return HQInquiryList(items=[inquiry_out(v) for v in result.items], page=result.page,
                         page_size=result.page_size, total=result.total)


@router.get("/inquiries/{inquiry_id}", response_model=HQInquiry, responses={**ERRORS, **NOT_FOUND},
            summary="Afgrænset inquiry-, ticketstatus- og bookingoverblik")
def get_hq_inquiry(inquiry_id: uuid.UUID, actor: HeadOfficeActor, db: DbSession) -> HQInquiry:
    return inquiry_out(hq_service.get_inquiry(db, inquiry_id))
