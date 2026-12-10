"""Medlemmets kladder, rettelser og afsendelse (FR-010–012).

Klienten angiver kun type, emne og tekst. Modtager, afsender og headers kommer fra ticketen
og konfigurationen. Tilstandsændrende kald kræver samme Origin og CSRF-token.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import CsrfActor, DbSession, MemberActor, get_mail_transport
from app.api.member_tickets import ERRORS, NOT_FOUND, message_out
from app.api.schemas.common import ErrorOut
from app.api.schemas.member import Message, MessageDraft, MessageEdit
from app.services import mail as mail_service

router = APIRouter(prefix="/api/member/tickets/{ticket_id}/messages", tags=["member"])

CONFLICT = {409: {"model": ErrorOut, "description": "Beskeden kan ikke redigeres/sendes i sin nuværende status"}}


@router.post("", status_code=201, response_model=Message, responses={**ERRORS, **NOT_FOUND},
             summary="Gem tilbud, afslag eller dialog som kladde")
def create_draft(ticket_id: uuid.UUID, body: MessageDraft, actor: MemberActor, _: CsrfActor, db: DbSession) -> Message:
    message = mail_service.create_draft(db, actor.member_site_id, ticket_id, body.kind, body.subject, body.text_body)
    return message_out(message)


@router.patch("/{message_id}", response_model=Message, responses={**ERRORS, **NOT_FOUND, **CONFLICT},
              summary="Ret medlemsoprettet kladde eller kendt fejlet tilbud/dialog")
def edit_draft(ticket_id: uuid.UUID, message_id: uuid.UUID, body: MessageEdit, actor: MemberActor,
               _: CsrfActor, db: DbSession) -> Message:
    message = mail_service.edit_draft(db, actor.member_site_id, ticket_id, message_id, body.subject, body.text_body)
    return message_out(message)


@router.post("/{message_id}/send", response_model=Message, responses={**ERRORS, **NOT_FOUND, **CONFLICT},
             summary="Send kladde eller genforsøg kendt fejl",
             description="200 beskriver det registrerede forsøg; læs status sent/failed/unknown. "
                         "sent = SMTP-accept. sending/unknown kan ikke genforsøges. Ændrer ikke bookingstatus.")
def send_message(ticket_id: uuid.UUID, message_id: uuid.UUID, actor: MemberActor, _: CsrfActor, db: DbSession,
                 send: Annotated[object, Depends(get_mail_transport)]) -> Message:
    message = mail_service.send_message(db, actor.member_site_id, ticket_id, message_id, send)
    return message_out(message)
