"""Kontrolfixture til analysen (contracts/analytics.md »Kontrolfixture«). Kun fiktive data.

Seks forespørgsler (lejrskole, modtaget i marts 2026), hver sendt til to steder:
  2 konverterede (den ene booket i april og senere aflyst), 2 afsluttet uden booking, 1 åben, 1 ukendt.
Forventet: demand 6, converted 2, closed_without_booking 2, open 1, unknown 1, denominator 4, rate 0.5.

Fixturen oprettes gennem de almindelige services (formular, booking, lukning), så den følger samme regler
som rigtige sager. Kun modtagelsestid og »ukendt udfald« sættes direkte, fordi de ikke kan opstå via API'et.
Idempotent: findes fixturen allerede, oprettes intet.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select, update

from app.data.models import Booking, Inquiry, MemberSite, Ticket
from app.services import bookings as booking_service
from app.services import inquiries as inquiry_service

FIXTURE_NAME = "Analysefixture (fiktiv)"
SITES = ("Danhostel Esbjerg", "Danhostel Odense")
MARCH = [datetime(2026, 3, d, 10, tzinfo=timezone.utc) for d in (2, 5, 9, 12, 16, 31)]
# 31. marts kl. 10 UTC er stadig marts i København. Bookingen på den sag registreres i april.
APRIL_BOOKING = datetime(2026, 4, 3, 9, tzinfo=timezone.utc)


def _submit(db, site_ids, received_at) -> Inquiry:
    data = inquiry_service.InquiryInput(
        group_type="lejrskole", group_name=FIXTURE_NAME, address="Fiktivvej 1", postal_code="6700", city="Esbjerg",
        country="Danmark", phone="+45 00 00 00 00", leader_name="Fiktiv Leder", leader_mobile="+45 00 00 00 01",
        leader_email="kunde01@example.org", people=20, men=9, women=9, group_leaders=2,
        arrival=date(2026, 5, 4), departure=date(2026, 5, 6), catering="Helpension", member_site_ids=tuple(site_ids),
    )
    receipt = inquiry_service.submit_inquiry(db, data, uuid.uuid4())
    db.execute(update(Inquiry).where(Inquiry.id == receipt.inquiry_id).values(received_at=received_at))
    db.commit()
    return db.get(Inquiry, receipt.inquiry_id)


def _tickets(db, inquiry) -> list[Ticket]:
    return list(db.scalars(select(Ticket).where(Ticket.inquiry_id == inquiry.id).order_by(Ticket.created_at, Ticket.id)))


def load(db) -> dict[str, int]:
    if db.scalar(select(Inquiry.id).where(Inquiry.group_name == FIXTURE_NAME).limit(1)):
        return {"fixture_inquiries_created": 0}
    site_ids = [db.scalar(select(MemberSite.id).where(MemberSite.name == n)) for n in SITES]
    inquiries = [_submit(db, site_ids, at) for at in MARCH]

    # 1–2: konverteret. Nr. 2 er sendt 31. marts og booket i april – tæller i marts.
    for inquiry in inquiries[:2]:
        ticket = _tickets(db, inquiry)[0]
        booking_service.register_booking(db, ticket.member_site_id, ticket.id, inquiry.arrival, inquiry.departure,
                                         True, ticket.version)
    db.execute(update(Inquiry).where(Inquiry.id == inquiries[1].id).values(first_confirmed_at=APRIL_BOOKING))
    db.execute(update(Booking).where(Booking.inquiry_id == inquiries[1].id).values(confirmed_at=APRIL_BOOKING))
    db.commit()
    # Den første konverterede aflyses senere: konverteringen består.
    first_booking = db.scalar(select(Booking).where(Booking.inquiry_id == inquiries[0].id))
    ticket = db.get(Ticket, first_booking.ticket_id)
    booking_service.cancel(db, ticket.member_site_id, first_booking.id, True, ticket.version)

    # 3–4: alle tickets afsluttet uden booking.
    for inquiry in inquiries[2:4]:
        for ticket in _tickets(db, inquiry):
            booking_service.close_without_booking(db, ticket.member_site_id, ticket.id, "declined", ticket.version)
    # 5: én ticket afsluttet, én stadig åben → åben.
    ticket = _tickets(db, inquiries[4])[0]
    booking_service.close_without_booking(db, ticket.member_site_id, ticket.id, "no_booking", ticket.version)
    # 6: udfald ikke dokumenteret (kan kun forekomme i denne fixture).
    db.execute(update(Inquiry).where(Inquiry.id == inquiries[5].id).values(outcome_known=False))
    db.commit()
    return {"fixture_inquiries_created": len(inquiries)}
