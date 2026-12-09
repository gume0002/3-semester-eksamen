"""Booking, søstertickets, bekræftelse, datoændring, aflysning og afslutning uden booking (US3).

FR-013–017, SC-004, KR-002. Kun fiktive data. SMTP erstattes af en kontrolleret transport; den
rigtige GreenMail-rundtur står i test_sibling_tickets.py.
"""

from __future__ import annotations

import threading
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from conftest import TEST_ORIGIN, inquiry_payload, login_as, new_key

from app.data.database import get_session_factory
from app.data.models import Booking, Inquiry, MailMessage, Ticket
from app.integrations.mail import SendOutcome
from app.services import mail as mail_service

pytestmark = pytest.mark.integration

SITES = ["Danhostel Esbjerg", "Danhostel Odense", "Danhostel Ribe"]
LOGINS = {"Danhostel Esbjerg": "esbjerg@danhostel.dk", "Danhostel Odense": "odense@danhostel.dk",
          "Danhostel Ribe": "ribe@danhostel.dk"}


@pytest.fixture
def inquiry(client, db, site_ids):
    res = client.post("/api/public/inquiries", json=inquiry_payload([site_ids[n] for n in SITES]), headers=new_key())
    assert res.status_code == 201
    return res.json()["id"]


def ticket_of(client, site_name) -> dict:
    """Log ind som stedet og returnér (csrf, ticketdetalje) for dets eneste ticket."""
    csrf = login_as(client, LOGINS[site_name])
    ticket_id = client.get("/api/member/tickets").json()["items"][0]["id"]
    return csrf, client.get(f"/api/member/tickets/{ticket_id}").json()


def book(client, csrf, ticket, arrival=None, departure=None, version=None, official=True):
    q = ticket["inquiry"]
    return client.put(f"/api/member/tickets/{ticket['id']}/booking", headers={"X-CSRF-Token": csrf}, json={
        "arrival": arrival or q["arrival"], "departure": departure or q["departure"],
        "official_registration_confirmed": official, "expected_version": version or ticket["version"]})


def states(db, inquiry_id) -> dict[str, str]:
    db.expire_all()
    return {t.member_site_id: (t.state, t.close_reason) for t in db.scalars(select(Ticket).where(Ticket.inquiry_id == inquiry_id))}


def test_booking_lukker_soestertickets_og_gemmer_en_bekraeftelse(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    res = book(client, csrf, ticket)
    assert res.status_code == 201, res.text
    b = res.json()
    assert (b["status"], b["confirmation_mail_status"], b["ticket_version"]) == ("confirmed", "pending", 2)

    db.expire_all()
    result = sorted(s for s in states(db, inquiry).values())
    assert result == [("booked", None), ("closed_without_booking", "booked_elsewhere"),
                      ("closed_without_booking", "booked_elsewhere")]
    assert db.get(Inquiry, uuid.UUID(inquiry)).first_confirmed_at is not None
    confirmations = db.scalars(select(MailMessage).where(MailMessage.kind == "booking_confirmation")).all()
    assert len(confirmations) == 1
    c = confirmations[0]
    assert (c.from_address, c.to_address, c.status) == ("esbjerg@example.org", "kunde01@example.org", "pending")
    assert ticket["reference"] in c.subject and c.raw_mime

    detail = client.get(f"/api/member/tickets/{ticket['id']}").json()
    assert detail["state"] == "booked" and detail["booking"]["id"] == b["id"]


def test_gentaget_identisk_registrering_giver_samme_booking_uden_ny_mail(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    first = book(client, csrf, ticket).json()
    again = book(client, csrf, ticket)  # samme (nu forældede) expected_version
    assert again.status_code == 200 and again.json()["id"] == first["id"]
    assert db.scalar(select(func.count()).select_from(MailMessage).where(MailMessage.kind == "booking_confirmation")) == 1
    other_dates = book(client, csrf, ticket, departure=(date.fromisoformat(ticket["inquiry"]["departure"]) + timedelta(days=1)).isoformat())
    assert other_dates.status_code == 409 and other_dates.json()["code"] == "booking_exists"


def test_soestersted_kan_ikke_ogsaa_booke(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    book(client, csrf, ticket)
    csrf2, sister = ticket_of(client, "Danhostel Odense")
    assert sister["state"] == "closed_without_booking"
    res = book(client, csrf2, sister)
    assert res.status_code == 409 and res.json()["code"] == "booking_exists"


def test_samtidige_vindere_giver_praecis_en_booking(client, db, inquiry):
    from app.main import create_app

    app = create_app()
    prepared = []
    for name in SITES:
        c = TestClient(app, base_url=TEST_ORIGIN, headers={"Origin": TEST_ORIGIN})
        csrf, ticket = ticket_of(c, name)
        prepared.append((c, csrf, ticket))
    barrier = threading.Barrier(len(prepared))
    codes = []

    def attempt(c, csrf, ticket):
        barrier.wait()
        codes.append(book(c, csrf, ticket).status_code)

    threads = [threading.Thread(target=attempt, args=p) for p in prepared]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [201, 409, 409]
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Booking)) == 1
    assert db.scalar(select(func.count()).select_from(MailMessage).where(MailMessage.kind == "booking_confirmation")) == 1


def test_forkert_version_og_manglende_officiel_registrering_afvises(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    res = book(client, csrf, ticket, version=ticket["version"] + 1)
    assert res.status_code == 409 and res.json()["code"] == "version_conflict"
    assert book(client, csrf, ticket, official=False).status_code == 422
    assert book(client, csrf, ticket, departure=ticket["inquiry"]["arrival"]).status_code == 422
    assert db.scalar(select(func.count()).select_from(Booking)) == 0


def test_fejlende_bekraeftelse_ruller_ikke_bookingen_tilbage(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    b = book(client, csrf, ticket).json()
    mail_service.send_pending_system_mails(get_session_factory(), lambda *a: SendOutcome("failed", "smtp_connect_failed"))
    detail = client.get(f"/api/member/tickets/{ticket['id']}").json()
    assert detail["state"] == "booked" and detail["booking"]["status"] == "confirmed"
    assert detail["booking"]["confirmation_mail_status"] == "failed"

    # Kendt fejl kan genforsøges manuelt med uændret indhold.
    from app.api.dependencies import get_mail_transport
    sent = []
    client.app.dependency_overrides[get_mail_transport] = lambda: (lambda raw, f, t: sent.append(raw) or SendOutcome("sent"))
    msg = db.scalar(select(MailMessage).where(MailMessage.kind == "booking_confirmation"))
    res = client.post(f"/api/member/tickets/{ticket['id']}/messages/{msg.id}/send", headers={"X-CSRF-Token": csrf})
    client.app.dependency_overrides.clear()
    assert res.json()["status"] == "sent" and sent == [msg.raw_mime]
    assert b["id"] == client.get(f"/api/member/tickets/{ticket['id']}").json()["booking"]["id"]


def calendar_bookings(client, start, end):
    data = client.get("/api/member/calendar", params={"from": start, "to": end}).json()
    return [(e["arrival"], e["departure"]) for e in data["events"] if e["source"] == "own_booking"]


def test_datoaendring_opdaterer_kalender_og_stopper_foraeldet_bekraeftelse(client, db, inquiry):
    mail_service.send_pending_system_mails(get_session_factory(), lambda *a: SendOutcome("sent"))  # formularmails
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    b = book(client, csrf, ticket).json()
    arrival = date.fromisoformat(b["arrival"])
    new_a, new_d = (arrival + timedelta(days=7)).isoformat(), (arrival + timedelta(days=9)).isoformat()
    span = ((arrival - timedelta(days=5)).isoformat(), (arrival + timedelta(days=30)).isoformat())
    assert calendar_bookings(client, *span) == [(b["arrival"], b["departure"])]

    res = client.patch(f"/api/member/bookings/{b['id']}", headers={"X-CSRF-Token": csrf}, json={
        "arrival": new_a, "departure": new_d, "official_registration_confirmed": True,
        "expected_version": b["ticket_version"]})
    assert res.status_code == 200, res.text
    updated = res.json()
    assert (updated["arrival"], updated["ticket_version"]) == (new_a, 3)
    assert updated["confirmation_mail_status"] == "failed"
    assert calendar_bookings(client, *span) == [(new_a, new_d)]
    # Den forældede bekræftelse sendes hverken af workeren eller manuelt.
    calls = []
    assert mail_service.send_pending_system_mails(get_session_factory(), lambda *a: calls.append(a) or SendOutcome("sent")) == 0
    msg = db.scalar(select(MailMessage).where(MailMessage.kind == "booking_confirmation"))
    retry = client.post(f"/api/member/tickets/{ticket['id']}/messages/{msg.id}/send", headers={"X-CSRF-Token": csrf})
    assert retry.status_code == 409 and retry.json()["code"] == "stale_booking" and calls == []
    # Forældet version afvises.
    stale = client.patch(f"/api/member/bookings/{b['id']}", headers={"X-CSRF-Token": csrf}, json={
        "arrival": new_a, "departure": new_d, "official_registration_confirmed": True, "expected_version": 2})
    assert stale.status_code == 409 and stale.json()["code"] == "version_conflict"


def test_aflysning_genaabner_intet_og_bevarer_konvertering(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    b = book(client, csrf, ticket).json()
    mail_service.send_pending_system_mails(get_session_factory(), lambda *a: SendOutcome("sent"))
    res = client.post(f"/api/member/bookings/{b['id']}/cancel", headers={"X-CSRF-Token": csrf},
                      json={"official_registration_confirmed": True, "expected_version": b["ticket_version"]})
    assert res.status_code == 200
    cancelled = res.json()
    assert cancelled["status"] == "cancelled" and cancelled["cancelled_at"]
    assert cancelled["confirmation_mail_status"] == "sent"  # allerede sendt bekræftelse ændres ikke
    result = sorted(states(db, inquiry).values())
    assert result == [("cancelled", None), ("closed_without_booking", "booked_elsewhere"),
                      ("closed_without_booking", "booked_elsewhere")]
    assert db.get(Inquiry, uuid.UUID(inquiry)).first_confirmed_at is not None
    span = (b["arrival"], (date.fromisoformat(b["departure"]) + timedelta(days=1)).isoformat())
    assert calendar_bookings(client, *span) == []
    h = {"X-CSRF-Token": csrf}
    v = cancelled["ticket_version"]
    assert client.post(f"/api/member/bookings/{b['id']}/cancel", headers=h,
                       json={"official_registration_confirmed": True, "expected_version": v}).status_code == 409
    assert client.patch(f"/api/member/bookings/{b['id']}", headers=h, json={
        "arrival": b["arrival"], "departure": b["departure"], "official_registration_confirmed": True,
        "expected_version": v}).status_code == 409
    ticket = client.get(f"/api/member/tickets/{ticket['id']}").json()
    assert book(client, csrf, ticket).json()["code"] == "booking_exists"


def test_afslutning_uden_booking_paa_alle_tickets(client, db, inquiry):
    from app.services.bookings import derive_inquiry_status

    for i, name in enumerate(SITES):
        csrf, ticket = ticket_of(client, name)
        url = f"/api/member/tickets/{ticket['id']}/close"
        res = client.post(url, headers={"X-CSRF-Token": csrf}, json={"reason": "declined", "expected_version": ticket["version"]})
        assert res.status_code == 200 and res.json()["state"] == "closed_without_booking"
        again = client.post(url, headers={"X-CSRF-Token": csrf}, json={"reason": "declined", "expected_version": 2})
        assert again.status_code == 409 and again.json()["code"] == "ticket_not_open"
        db.expire_all()
        inq = db.get(Inquiry, uuid.UUID(inquiry))
        ticket_states = [s for s, _ in states(db, inquiry).values()]
        expected = "closed_without_booking" if i == len(SITES) - 1 else "open"
        assert derive_inquiry_status(inq, ticket_states) == expected
    assert db.scalar(select(func.count()).select_from(MailMessage).where(MailMessage.kind == "booking_confirmation")) == 0


def test_kun_ticketens_medlem_kan_aendre_udfaldet(client, db, inquiry):
    csrf, ticket = ticket_of(client, "Danhostel Esbjerg")
    b = book(client, csrf, ticket).json()
    csrf_aalborg = login_as(client, "aalborg@danhostel.dk")
    h = {"X-CSRF-Token": csrf_aalborg}
    body = {"official_registration_confirmed": True, "expected_version": b["ticket_version"]}
    assert client.post(f"/api/member/bookings/{b['id']}/cancel", headers=h, json=body).status_code == 404
    assert client.patch(f"/api/member/bookings/{b['id']}", headers=h,
                        json={**body, "arrival": b["arrival"], "departure": b["departure"]}).status_code == 404
    assert client.post(f"/api/member/tickets/{ticket['id']}/close", headers=h,
                       json={"reason": "declined", "expected_version": 1}).status_code == 404
    login_as(client, "hovedkontor@danhostel.dk")
    assert client.post(f"/api/member/bookings/{b['id']}/cancel", json=body).status_code == 403
    csrf = login_as(client, "esbjerg@danhostel.dk")
    assert client.post(f"/api/member/bookings/{b['id']}/cancel", json=body).status_code == 403  # uden CSRF
