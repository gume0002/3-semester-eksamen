"""Forespørgslens udledte status og bookingrequestets krav (FR-013–016, data-model.md)."""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.api.schemas.member import BookingCancel, BookingCreate, CloseTicket
from app.data.models import Inquiry
from app.services.bookings import derive_inquiry_status


def inquiry(confirmed=False, known=True):
    return Inquiry(first_confirmed_at=datetime(2027, 1, 1, tzinfo=timezone.utc) if confirmed else None,
                   outcome_known=known)


def test_status_udledes_i_prioriteret_raekkefoelge():
    assert derive_inquiry_status(inquiry(), ["open", "closed_without_booking"]) == "open"
    assert derive_inquiry_status(inquiry(), ["closed_without_booking"] * 3) == "closed_without_booking"
    assert derive_inquiry_status(inquiry(confirmed=True), ["booked", "closed_without_booking"]) == "converted"
    # Aflysning fjerner ikke den historiske konvertering.
    assert derive_inquiry_status(inquiry(confirmed=True), ["cancelled", "closed_without_booking"]) == "converted"
    assert derive_inquiry_status(inquiry(known=False), ["open"]) == "unknown"


def test_officiel_registrering_skal_bekraeftes_i_requestet():
    base = {"arrival": date(2027, 3, 1), "departure": date(2027, 3, 3), "expected_version": 1}
    assert BookingCreate(**base, official_registration_confirmed=True)
    for value in (False, None):
        with pytest.raises(ValidationError):
            BookingCreate(**base, official_registration_confirmed=value)
    with pytest.raises(ValidationError):
        BookingCreate(**base)
    with pytest.raises(ValidationError):
        BookingCancel(official_registration_confirmed=True, expected_version=0)


def test_medlemmet_kan_ikke_selv_vaelge_booked_elsewhere():
    with pytest.raises(ValidationError):
        CloseTicket(expected_version=1, reason="booked_elsewhere")
