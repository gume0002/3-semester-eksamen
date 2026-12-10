"""HQ-dashboard og Tableau-CSV (US5). Begge bruger samme analysetjeneste og samme filtre.

Kun en hovedkontorsession har adgang. CSV'en indeholder kun tællefelter (ingen kontakter, mails eller tilbud).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.dependencies import DbSession, HeadOfficeActor
from app.api.member_tickets import ERRORS
from app.api.schemas.common import ErrorOut
from app.api.schemas.hq import AnalyticsBucket, AnalyticsCounts, Dashboard
from app.api.schemas.inquiries import GroupType
from app.services import analytics as analytics_service

router = APIRouter(prefix="/api/hq", tags=["head_office"])

ReceivedFrom = Annotated[date | None, Query(description="Inklusiv lokal dato, Europe/Copenhagen")]
ReceivedTo = Annotated[date | None, Query(description="Eksklusiv lokal dato, Europe/Copenhagen")]


def counts_out(c: analytics_service.Counts) -> dict:
    return dict(demand=c.demand, converted=c.converted, closed_without_booking=c.closed_without_booking,
                open=c.open, unknown=c.unknown, denominator=c.denominator, conversion_rate=c.conversion_rate,
                active_bookings=c.active_bookings, cancelled_bookings=c.cancelled_bookings)


@router.get("/dashboard", response_model=Dashboard, responses=ERRORS,
            summary="Fælles tællere pr. modtagelsesmåned/type og total")
def get_hq_dashboard(actor: HeadOfficeActor, db: DbSession, received_from: ReceivedFrom = None,
                     received_to: ReceivedTo = None, group_type: GroupType | None = None) -> Dashboard:
    snap = analytics_service.compute(db, received_from, received_to, group_type)
    return Dashboard(
        generated_at=snap.generated_at, dataset_kind=snap.dataset_kind, totals=AnalyticsCounts(**counts_out(snap.totals)),
        buckets=[AnalyticsBucket(received_month=b.received_month, group_type=b.group_type, **counts_out(b.counts))
                 for b in snap.buckets],
    )


@router.get(
    "/analytics.csv",
    response_class=Response,
    responses={
        200: {"description": "UTF-8 CSV jf. analytics.md; ingen kontakt- eller mailfelter",
              "content": {"text/csv": {"schema": {"type": "string"}}}},
        401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut},
    },
    summary="Dataminimeret Tableau-snapshot med samme beregning som dashboard",
)
def export_hq_analytics(actor: HeadOfficeActor, db: DbSession, received_from: ReceivedFrom = None,
                        received_to: ReceivedTo = None, group_type: GroupType | None = None) -> Response:
    snap = analytics_service.compute(db, received_from, received_to, group_type)
    stamp = snap.generated_at.strftime("%Y%m%dT%H%M%SZ")
    return Response(
        content=analytics_service.to_csv(snap).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="danhostel-analyse-{stamp}.csv"',
                 "Cache-Control": "no-store"},
    )
