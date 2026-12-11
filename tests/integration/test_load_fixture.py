"""Belastningsfixturen følger systemets regler (T060, KR-004, FR-023, contracts/analytics.md).

Testen bruger et mindre udsnit (300 sager), så den kører hurtigt. Den fulde mængde (3.000) kontrolleres af
den manuelle kørsel i docs/validation/load-fixture.md.
"""

from __future__ import annotations

from collections import Counter

import pytest
from sqlalchemy import func, select

from app.data.models import Booking, Inquiry, MailMessage, Ticket
from app.demo import load_fixture
from app.services import analytics

pytestmark = pytest.mark.integration

N = 300


@pytest.fixture
def loaded(db):
    assert load_fixture.load(db, N) == {"load_inquiries_created": N}
    return db


def test_idempotent_og_reproducerbar(loaded):
    before = Counter(loaded.scalars(select(Inquiry.group_type)))
    assert load_fixture.load(loaded, N) == {"load_inquiries_created": 0}
    assert Counter(loaded.scalars(select(Inquiry.group_type))) == before


def test_tickets_og_tidsrum(loaded):
    per_inquiry = Counter(loaded.scalars(select(Ticket.inquiry_id)))
    assert len(per_inquiry) == N and set(per_inquiry.values()) <= {1, 2, 3}
    first, last = loaded.execute(select(func.min(Inquiry.received_at), func.max(Inquiry.received_at))).one()
    assert first >= load_fixture.REFERENCE.replace(year=2025) and last < load_fixture.REFERENCE
    assert all(name.startswith(load_fixture.GROUP_NAME_PREFIX) for name in loaded.scalars(select(Inquiry.group_name)))


def test_ingen_mails_venter_paa_afsendelse(loaded):
    # Historikken er gemt som sendt/modtaget, så mailworkeren ikke sender tusindvis af testmails.
    statuses = set(loaded.scalars(select(MailMessage.status)))
    assert statuses <= {"sent", "received"}
    tickets = loaded.scalar(select(func.count()).select_from(Ticket))
    notifications = loaded.scalar(select(func.count()).where(MailMessage.kind == "form_notification"))
    assert notifications == tickets


def test_bookingregler_overholdes(loaded):
    bookings = list(loaded.scalars(select(Booking)))
    assert bookings, "fixturen skal indeholde bookinger"
    for booking in bookings:
        inquiry = loaded.get(Inquiry, booking.inquiry_id)
        assert inquiry.first_confirmed_at is not None  # også når bookingen senere er aflyst
        tickets = list(loaded.scalars(select(Ticket).where(Ticket.inquiry_id == inquiry.id)))
        winner = next(t for t in tickets if t.id == booking.ticket_id)
        assert booking.confirmed_at < load_fixture.REFERENCE  # historisk tidspunkt via servicens `at`
        assert winner.state == ("booked" if booking.status == "confirmed" else "cancelled")
        assert all(t.state == "closed_without_booking" and t.close_reason == "booked_elsewhere"
                   for t in tickets if t.id != winner.id)
        confirmations = loaded.scalar(select(func.count()).where(
            MailMessage.ticket_id == winner.id, MailMessage.kind == "booking_confirmation"))
        assert confirmations == 1


def test_analysen_taeller_hver_forespoergsel_een_gang(loaded):
    snapshot = analytics.compute(loaded, None, None, None)
    t = snapshot.totals
    assert t.demand == N
    assert t.converted + t.closed_without_booking + t.open + t.unknown == N
    assert t.converted == loaded.scalar(select(func.count()).select_from(Booking))
    assert 0 < t.conversion_rate < 1 and t.unknown >= 0
    assert len({b.received_month for b in snapshot.buckets}) == 12
