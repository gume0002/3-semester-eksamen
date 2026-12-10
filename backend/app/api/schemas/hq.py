"""Hovedkontorets skemaer (US4, FR-019–020, SC-003–004).

Bevidst dataminimeret og adskilt fra medlemmets skemaer: forespørgsel, status pr. sted og
bookingudfald. ALDRIG gruppenavn, kontaktfelter, mailtekst, tilbud, rå MIME eller kalender.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.api.schemas.common import StrictModel
from app.api.schemas.inquiries import GroupType


class HQTicketStatus(StrictModel):
    member_site_id: uuid.UUID
    ticket_id: uuid.UUID
    state: Literal["open", "booked", "closed_without_booking", "cancelled"]
    close_reason: Literal["no_booking", "declined", "customer_withdrew", "booked_elsewhere"] | None


class HQBooking(StrictModel):
    member_site_id: uuid.UUID
    arrival: date
    departure: date
    status: Literal["confirmed", "cancelled"]


class HQInquiry(StrictModel):
    id: uuid.UUID
    received_at: datetime
    group_type: GroupType
    people: int = Field(ge=1)
    arrival: date
    departure: date
    outcome: Literal["open", "converted", "closed_without_booking", "unknown"]
    tickets: list[HQTicketStatus]
    booking: HQBooking | None


class HQInquiryList(StrictModel):
    items: list[HQInquiry]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


# --- US5: dashboard -------------------------------------------------------------------------


class AnalyticsCounts(StrictModel):
    demand: int = Field(ge=0)
    converted: int = Field(ge=0)
    closed_without_booking: int = Field(ge=0)
    open: int = Field(ge=0)
    unknown: int = Field(ge=0)
    denominator: int = Field(ge=0)
    conversion_rate: float | None = Field(ge=0, le=1)
    active_bookings: int = Field(ge=0)
    cancelled_bookings: int = Field(ge=0)


class AnalyticsBucket(AnalyticsCounts):
    received_month: date
    group_type: GroupType


class Dashboard(StrictModel):
    generated_at: datetime
    dataset_kind: Literal["fictional_operational_demo"]
    totals: AnalyticsCounts
    buckets: list[AnalyticsBucket]
