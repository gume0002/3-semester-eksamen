"""Offentlige endpoints for kundeformularen (ingen kundekonto)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response

from app.api.dependencies import DbSession, require_json_from_allowed_origin
from app.api.schemas.common import ErrorOut
from app.api.schemas.inquiries import InquiryCreate, InquiryReceiptOut, MemberSiteOut
from app.services import inquiries as inquiry_service
from app.services import member_sites as site_service

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/member-sites", response_model=list[MemberSiteOut], summary="Aktive valgbare medlemssteder")
def list_member_sites(db: DbSession) -> list[MemberSiteOut]:
    return [MemberSiteOut(id=s.id, name=s.name) for s in site_service.list_selectable_sites(db)]


@router.post(
    "/inquiries",
    status_code=201,
    response_model=InquiryReceiptOut,
    responses={
        200: {"model": InquiryReceiptOut, "description": "Samme indsendelse gentaget"},
        403: {"model": ErrorOut},
        409: {"model": ErrorOut},
        422: {"model": ErrorOut},
        429: {"model": ErrorOut},
    },
    dependencies=[Depends(require_json_from_allowed_origin)],
    summary="Gem valideret formular, forespørgsel, tickets og formularmails",
    description=(
        "Kvitteringen betyder, at sagen er gemt – ikke at mailen er leveret. "
        "Brug en ny Idempotency-Key pr. bevidst indsendelse; samme nøgle og indhold giver samme kvittering."
    ),
)
def create_inquiry(
    body: InquiryCreate,
    response: Response,
    db: DbSession,
    idempotency_key: Annotated[uuid.UUID, Header(alias="Idempotency-Key")],
) -> InquiryReceiptOut:
    data = inquiry_service.InquiryInput(
        **body.model_dump(exclude={"member_site_ids", "ean", "comments"}),
        member_site_ids=tuple(body.member_site_ids),
        ean=body.ean or None,
        comments=body.comments or None,
    )
    receipt = inquiry_service.submit_inquiry(db, data, idempotency_key)
    if not receipt.created:
        response.status_code = 200
    return InquiryReceiptOut(id=receipt.inquiry_id, received_at=receipt.received_at, ticket_count=receipt.ticket_count)
