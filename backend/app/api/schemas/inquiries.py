"""Skemaer for den offentlige formular (form og længder; forretningsregler ligger i services)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import EmailStr, Field, StringConstraints

from app.api.schemas.common import StrictModel


def _text(max_length: int) -> type[str]:
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]


def _optional_text(max_length: int) -> type[str]:
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=max_length)]


GroupType = Literal["lejrskole", "sport", "gruppe", "moede_og_kursus"]


class InquiryCreate(StrictModel):
    """Antal personer inkluderer ledere; mænd + kvinder ≤ personer; ledere ≤ personer.
    Afrejse > ankomst. Alternative datoer angives som et par. 1–3 forskellige aktive steder."""

    group_type: GroupType
    group_name: _text(200)
    address: _text(300)
    postal_code: _text(20)
    city: _text(100)
    country: _text(100)
    phone: _text(50)
    leader_name: _text(200)
    leader_mobile: _text(50)
    leader_email: Annotated[EmailStr, StringConstraints(max_length=254)]
    people: int = Field(ge=1, le=10_000)
    men: int = Field(ge=0, le=10_000)
    women: int = Field(ge=0, le=10_000)
    group_leaders: int = Field(ge=0, le=10_000)
    arrival: date
    departure: date
    catering: _text(1000)
    alternative_arrival: date | None = None
    alternative_departure: date | None = None
    ean: _optional_text(30) | None = None
    comments: _optional_text(5000) | None = None
    member_site_ids: list[uuid.UUID] = Field(min_length=1, max_length=3)


class InquiryReceiptOut(StrictModel):
    id: uuid.UUID
    received_at: datetime
    ticket_count: int = Field(ge=1, le=3)


class MemberSiteOut(StrictModel):
    id: uuid.UUID
    name: str
