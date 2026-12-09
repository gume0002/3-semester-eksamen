"""Medlemmets kalender med tydeligt fiktiv demokilde (FR-008–009, FR-017, FR-020).

Kun medlemmet ser sin egen kalender. Hovedkontoret har intet kalenderendpoint (403).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.dependencies import CsrfActor, DbSession, MemberActor, get_calendar_source
from app.api.member_tickets import ERRORS, NOT_FOUND
from app.api.schemas.common import ErrorOut
from app.api.schemas.member import Availability, Calendar, CalendarConnection, CalendarEvent
from app.data.models import DemoCalendarConnection
from app.services import calendar as calendar_service

router = APIRouter(prefix="/api/member/calendar", tags=["member"])

Source = Annotated[object, Depends(get_calendar_source)]


def connection_out(c: DemoCalendarConnection | None) -> CalendarConnection:
    if c is None or not c.connected:
        return CalendarConnection(connected=False, is_demo=True, snapshot_at=None, valid_until=None, source_error=None)
    return CalendarConnection(connected=True, is_demo=True, snapshot_at=c.snapshot_at, valid_until=c.valid_until,
                              source_error=c.source_error)


@router.get("", response_model=Calendar, responses={**ERRORS, **NOT_FOUND},
            summary="Egne kalenderlag og ticketens vejledende kapacitet",
            description="Intet HQ-feed. `to` er eksklusiv. Kildefejl vises som source_error og unknown.")
def get_own_calendar(
    actor: MemberActor,
    db: DbSession,
    source: Source,
    from_: Annotated[date, Query(alias="from")],
    to: date,
    ticket_id: uuid.UUID | None = None,
) -> Calendar:
    view = calendar_service.get_calendar(db, actor.member_site_id, from_, to, ticket_id, source)
    return Calendar(
        connection=connection_out(view.connection),
        events=[CalendarEvent(id=e.id, source=e.source, title=e.title, arrival=e.arrival, departure=e.departure,
                              is_demo=e.is_demo) for e in view.events],
        availability=[Availability(period=a.period, arrival=a.arrival, departure=a.departure, state=a.state,
                                   reason=a.reason, is_demo=True, snapshot_at=a.snapshot_at,
                                   valid_until=a.valid_until) for a in view.availability],
    )


@router.post("/demo-connection", response_model=CalendarConnection, responses=ERRORS,
             summary="Aktivér intern fiktiv kalenderkilde og hent snapshot")
def connect_demo_calendar(actor: MemberActor, _: CsrfActor, db: DbSession, source: Source) -> CalendarConnection:
    return connection_out(calendar_service.connect(db, actor.member_site_id, source))


@router.delete("/demo-connection", status_code=204, response_class=Response, responses=ERRORS,
               summary="Fjern demotilslutning; kalenderen forbliver tilgængelig")
def disconnect_demo_calendar(actor: MemberActor, _: CsrfActor, db: DbSession) -> Response:
    calendar_service.disconnect(db, actor.member_site_id)
    return Response(status_code=204)


@router.post("/demo-connection/refresh", response_model=CalendarConnection,
             responses={**ERRORS, 409: {"model": ErrorOut, "description": "Demokalenderen er ikke tilsluttet"}},
             summary="Genhent fiktivt snapshot; fem minutters teknisk demogyldighed")
def refresh_demo_calendar(actor: MemberActor, _: CsrfActor, db: DbSession, source: Source) -> CalendarConnection:
    return connection_out(calendar_service.refresh(db, actor.member_site_id, source))
