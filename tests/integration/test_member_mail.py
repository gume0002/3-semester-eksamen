"""Medlemsafgrænsede tickets, kladder, afsendelse og sikker indlæsning af svar (US2).

FR-007, FR-010–012, FR-019–020, SC-002–003, KR-002 og contracts/mail.md. Kun fiktive data.
SMTP erstattes her af en kontrolleret transport; den rigtige GreenMail-rundtur står i
test_mail_roundtrip.py.
"""

from __future__ import annotations

import logging
import uuid
from email.message import EmailMessage

import pytest
from sqlalchemy import func, select

from conftest import inquiry_payload, login_as, new_key

from app.api.dependencies import get_mail_transport
from app.data.models import MailboxReceipt, MailMessage, MemberSite, SendAttempt, Ticket
from app.integrations.mail import SendOutcome
from app.services import mail as mail_service

pytestmark = pytest.mark.integration

ESBJERG, ODENSE, RIBE = "Danhostel Esbjerg", "Danhostel Odense", "Danhostel Ribe"


class FakeTransport:
    """Registrerer kald og returnerer et fastlagt resultat."""

    def __init__(self, result="sent", error=None):
        self.outcome = SendOutcome(result, error)
        self.calls: list[tuple[bytes, str, str]] = []

    def __call__(self, raw, from_address, to_address):
        self.calls.append((raw, from_address, to_address))
        return self.outcome


@pytest.fixture
def transport(client):
    fake = FakeTransport()
    client.app.dependency_overrides[get_mail_transport] = lambda: fake.__call__
    yield fake
    client.app.dependency_overrides.clear()


def create_inquiry(client, site_ids, names, **overrides) -> None:
    """Indsend en fiktiv forespørgsel til de navngivne steder."""
    payload = inquiry_payload([site_ids[n] for n in names], **overrides)
    res = client.post("/api/public/inquiries", json=payload, headers=new_key())
    assert res.status_code == 201, res.text


def tickets_by_site(db) -> dict[str, list[Ticket]]:
    """Tickets pr. stednavn i oprettelsesrækkefølge."""
    rows = db.execute(select(Ticket, MemberSite.name).join(MemberSite, MemberSite.id == Ticket.member_site_id)
                      .order_by(Ticket.created_at, Ticket.reference)).all()
    result: dict[str, list[Ticket]] = {}
    for ticket, name in rows:
        result.setdefault(name, []).append(ticket)
    return result


@pytest.fixture
def esbjerg(client, db, site_ids):
    """Esbjerg logget ind med én ticket (delt med Odense og Ribe). Returnerer (csrf, ticket_id)."""
    create_inquiry(client, site_ids, [ESBJERG, ODENSE, RIBE])
    db.expire_all()
    ticket = tickets_by_site(db)[ESBJERG][0]
    csrf = login_as(client, "esbjerg@danhostel.dk")
    return csrf, str(ticket.id)


def draft(client, csrf, ticket_id, kind="offer", subject="Tilbud på lejrskole", text="Vi kan tilbyde 25 senge."):
    res = client.post(f"/api/member/tickets/{ticket_id}/messages",
                      json={"kind": kind, "subject": subject, "text_body": text}, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 201, res.text
    return res.json()


def send(client, csrf, ticket_id, message_id):
    return client.post(f"/api/member/tickets/{ticket_id}/messages/{message_id}/send", headers={"X-CSRF-Token": csrf})


# --- Adgang (FR-019–020, SC-003; T008-rest) ---------------------------------------------------


def test_medlem_ser_kun_egne_tickets(client, db, site_ids):
    create_inquiry(client, site_ids, [ESBJERG, ODENSE])
    create_inquiry(client, site_ids, [ODENSE])
    login_as(client, "esbjerg@danhostel.dk")
    data = client.get("/api/member/tickets").json()
    assert data["total"] == 1 and len(data["items"]) == 1
    assert data["items"][0]["reference"].startswith("DH-")
    assert data["items"][0]["source_mail_status"] == "pending"

    login_as(client, "odense@danhostel.dk")
    assert client.get("/api/member/tickets").json()["total"] == 2
    assert client.get("/api/member/tickets", params={"state": "booked"}).json()["total"] == 0
    page = client.get("/api/member/tickets", params={"page": 2, "page_size": 1}).json()
    assert (page["page"], page["page_size"], page["total"], len(page["items"])) == (2, 1, 2, 1)


def test_anden_medlems_ticket_giver_404_paa_alle_endpoints(client, db, site_ids, transport):
    create_inquiry(client, site_ids, [ODENSE])
    db.expire_all()
    other = str(tickets_by_site(db)[ODENSE][0].id)
    other_msg = str(db.scalar(select(MailMessage.id)))
    csrf = login_as(client, "esbjerg@danhostel.dk")
    h = {"X-CSRF-Token": csrf}
    responses = [
        client.get(f"/api/member/tickets/{other}"),
        client.get(f"/api/member/tickets/{other}/messages"),
        client.post(f"/api/member/tickets/{other}/messages", json={"kind": "offer", "subject": "x", "text_body": "x"}, headers=h),
        client.patch(f"/api/member/tickets/{other}/messages/{other_msg}", json={"subject": "x", "text_body": "x"}, headers=h),
        client.post(f"/api/member/tickets/{other}/messages/{other_msg}/send", headers=h),
        client.get("/api/member/calendar", params={"from": "2027-01-01", "to": "2027-02-01", "ticket_id": other}),
        client.get(f"/api/member/tickets/{uuid.uuid4()}"),
    ]
    assert [r.status_code for r in responses] == [404] * len(responses)
    assert transport.calls == []
    # Svaret afslører intet om den anden ticket.
    assert "DH-" not in responses[0].text


def test_hovedkontoret_har_ingen_adgang_til_tickets_mails_eller_kalender(client, db, site_ids):
    create_inquiry(client, site_ids, [ESBJERG])
    db.expire_all()
    ticket = str(tickets_by_site(db)[ESBJERG][0].id)
    login_as(client, "hovedkontor@danhostel.dk")
    for path in ["/api/member/tickets", f"/api/member/tickets/{ticket}", f"/api/member/tickets/{ticket}/messages"]:
        res = client.get(path)
        assert res.status_code == 403 and res.json()["code"] == "role_forbidden", path
    assert client.get("/api/member/calendar", params={"from": "2027-01-01", "to": "2027-02-01"}).status_code == 403


def test_ticketdetalje_viser_formularen_men_aldrig_raa_mime(client, esbjerg):
    csrf, ticket_id = esbjerg
    detail = client.get(f"/api/member/tickets/{ticket_id}").json()
    assert detail["inquiry"]["leader_email"] == "kunde01@example.org"
    assert detail["booking"] is None and detail["source_mail_status"] == "pending"
    assert "alternative_arrival" not in detail["inquiry"]  # valgfrit felt udelades, når det er tomt
    history = client.get(f"/api/member/tickets/{ticket_id}/messages").json()
    assert history["total"] == 1
    form_mail = history["items"][0]
    assert form_mail["kind"] == "form_notification" and form_mail["direction"] == "outgoing"
    assert "raw_mime" not in form_mail and "reply_to" not in form_mail


# --- Kladder og afsendelse (FR-010, FR-012) --------------------------------------------------


def test_kladde_faar_modtager_og_afsender_fra_ticketen(client, db, esbjerg):
    csrf, ticket_id = esbjerg
    m = draft(client, csrf, ticket_id)
    assert m["status"] == "draft" and m["direction"] == "outgoing"
    assert m["to_address"] == "kunde01@example.org"
    assert m["from_address"] == "esbjerg@example.org"
    assert m["subject"].startswith("[DH-") and "Tilbud på lejrskole" in m["subject"]

    # Klienten kan hverken vælge modtager, afsender eller headers.
    res = client.post(f"/api/member/tickets/{ticket_id}/messages", headers={"X-CSRF-Token": csrf},
                      json={"kind": "offer", "subject": "x", "text_body": "x", "to_address": "fremmed@example.org"})
    assert res.status_code == 422
    res = client.post(f"/api/member/tickets/{ticket_id}/messages", headers={"X-CSRF-Token": csrf},
                      json={"kind": "form_notification", "subject": "x", "text_body": "x"})
    assert res.status_code == 422


def test_laengdegraenser_og_csrf(client, esbjerg):
    csrf, ticket_id = esbjerg
    url = f"/api/member/tickets/{ticket_id}/messages"
    h = {"X-CSRF-Token": csrf}
    assert client.post(url, json={"kind": "offer", "subject": "x" * 201, "text_body": "x"}, headers=h).status_code == 422
    assert client.post(url, json={"kind": "offer", "subject": "x", "text_body": "x" * 32_001}, headers=h).status_code == 422
    assert client.post(url, json={"kind": "offer", "subject": "x", "text_body": "x" * 32_000}, headers=h).status_code == 201
    injected = client.post(url, json={"kind": "offer", "subject": "Tilbud\r\nBcc: fremmed@example.org", "text_body": "x"}, headers=h)
    assert injected.status_code == 422 and injected.json()["code"] == "message_subject_invalid"
    assert client.post(url, json={"kind": "offer", "subject": "x", "text_body": "x"}).status_code == 403
    assert client.post(url, json={"kind": "offer", "subject": "x", "text_body": "x"},
                       headers={**h, "Origin": "http://evil.example"}).status_code == 403


def test_afsendelse_gemmer_forsoeg_og_aendrer_ikke_ticketstatus(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg
    m = draft(client, csrf, ticket_id, text="<b>Ikke HTML</b>")
    res = send(client, csrf, ticket_id, m["id"])
    assert res.status_code == 200
    sent = res.json()
    assert sent["status"] == "sent" and sent["accepted_at"] is not None
    raw, from_address, to_address = transport.calls[0]
    assert (from_address, to_address) == ("esbjerg@example.org", "kunde01@example.org")
    assert b"<b>Ikke HTML</b>" in raw and b"Content-Type: text/plain" in raw
    db.expire_all()
    assert db.get(Ticket, uuid.UUID(ticket_id)).state == "open"
    attempts = db.scalars(select(SendAttempt).where(SendAttempt.mail_message_id == uuid.UUID(m["id"]))).all()
    assert [a.result for a in attempts] == ["sent"]
    # En sendt mail kan hverken sendes igen eller redigeres.
    assert send(client, csrf, ticket_id, m["id"]).status_code == 409
    assert client.patch(f"/api/member/tickets/{ticket_id}/messages/{m['id']}", headers={"X-CSRF-Token": csrf},
                        json={"subject": "x", "text_body": "x"}).status_code == 409


def test_kendt_fejl_bevarer_tekst_kan_rettes_og_genforsoeges(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg
    m = draft(client, csrf, ticket_id, text="Første udgave")
    transport.outcome = SendOutcome("failed", "smtp_recipient_refused")
    failed = send(client, csrf, ticket_id, m["id"]).json()
    assert failed["status"] == "failed" and failed["error_code"] == "smtp_recipient_refused"
    assert failed["text_body"] == "Første udgave"
    db.expire_all()
    first_id = db.get(MailMessage, uuid.UUID(m["id"])).internet_message_id

    edited = client.patch(f"/api/member/tickets/{ticket_id}/messages/{m['id']}", headers={"X-CSRF-Token": csrf},
                          json={"subject": "Rettet tilbud", "text_body": "Anden udgave"})
    assert edited.status_code == 200 and edited.json()["status"] == "draft"

    transport.outcome = SendOutcome("sent")
    assert send(client, csrf, ticket_id, m["id"]).json()["status"] == "sent"
    db.expire_all()
    message = db.get(MailMessage, uuid.UUID(m["id"]))
    assert message.internet_message_id != first_id  # ny MIME/Message-ID efter rettelse
    attempts = db.scalars(select(SendAttempt).where(SendAttempt.mail_message_id == message.id)
                          .order_by(SendAttempt.started_at)).all()
    assert [a.result for a in attempts] == ["failed", "sent"]
    assert attempts[0].content_hash != attempts[1].content_hash  # tidligere forsøg er bevaret


def test_uafklaret_afsendelse_kan_ikke_gensendes_eller_redigeres(client, esbjerg, transport):
    csrf, ticket_id = esbjerg
    m = draft(client, csrf, ticket_id)
    transport.outcome = SendOutcome("unknown", "smtp_interrupted")
    assert send(client, csrf, ticket_id, m["id"]).json()["status"] == "unknown"
    again = send(client, csrf, ticket_id, m["id"])
    assert again.status_code == 409 and again.json()["code"] == "message_unknown"
    assert client.patch(f"/api/member/tickets/{ticket_id}/messages/{m['id']}", headers={"X-CSRF-Token": csrf},
                        json={"subject": "x", "text_body": "x"}).status_code == 409
    assert len(transport.calls) == 1


def test_systemmail_er_uforanderlig_men_kendt_fejl_kan_genforsoeges(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg
    form_mail = db.scalar(select(MailMessage).where(MailMessage.ticket_id == uuid.UUID(ticket_id)))
    url = f"/api/member/tickets/{ticket_id}/messages/{form_mail.id}"
    assert client.patch(url, json={"subject": "x", "text_body": "x"}, headers={"X-CSRF-Token": csrf}).status_code == 409
    assert send(client, csrf, ticket_id, form_mail.id).status_code == 409  # pending: workeren sender

    form_mail.status, form_mail.error_code = "failed", "smtp_connect_failed"
    original = (form_mail.raw_mime, form_mail.internet_message_id)
    db.commit()
    assert send(client, csrf, ticket_id, form_mail.id).json()["status"] == "sent"
    assert transport.calls[0][0] == original[0]  # præcis samme bytes og Message-ID
    db.expire_all()
    assert db.get(MailMessage, form_mail.id).internet_message_id == original[1]


# --- Indlæsning af kundesvar (FR-011–012, SC-003) --------------------------------------------


def reply_mime(from_address, to_address, in_reply_to, subject="Re: tilbud", text="Tak, det lyder godt",
               message_id=None) -> bytes:
    msg = EmailMessage()
    msg["From"] = from_address
    msg["To"] = to_address
    msg["Subject"] = subject
    msg["Message-ID"] = message_id or f"<{uuid.uuid4()}@kunde.example.org>"
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(text)
    return bytes(msg)


def sent_offer(client, db, csrf, ticket_id) -> MailMessage:
    m = draft(client, csrf, ticket_id)
    assert send(client, csrf, ticket_id, m["id"]).json()["status"] == "sent"
    db.expire_all()
    return db.get(MailMessage, uuid.UUID(m["id"]))


def site(db, name) -> MemberSite:
    return db.scalar(select(MemberSite).where(MemberSite.name == name))


def ingest(db, site_name, raw, uid, uidvalidity=1):
    s = site(db, site_name)
    return mail_service.ingest_fetched_mail(db, s, s.mailbox_address, uidvalidity, uid, raw, len(raw))


def test_svar_paa_tilbud_knyttes_til_rette_ticket_og_ses_kun_af_stedet(client, db, esbjerg, transport, caplog):
    csrf, ticket_id = esbjerg
    offer = sent_offer(client, db, csrf, ticket_id)
    raw = reply_mime("kunde01@example.org", "esbjerg@example.org", offer.internet_message_id,
                     text="Hemmeligt svar fra kunden")
    caplog.set_level(logging.DEBUG)
    receipt = ingest(db, ESBJERG, raw, uid=1)
    assert receipt.result == "linked"
    assert "Hemmeligt svar fra kunden" not in caplog.text and "kunde01@example.org" not in caplog.text

    history = client.get(f"/api/member/tickets/{ticket_id}/messages").json()["items"]
    reply = history[-1]
    assert (reply["direction"], reply["status"], reply["kind"]) == ("incoming", "received", "dialogue")
    assert reply["text_body"].strip() == "Hemmeligt svar fra kunden"

    # Odense har en ticket på samme forespørgsel, men ser ikke Esbjergs dialog.
    login_as(client, "odense@danhostel.dk")
    odense_ticket = client.get("/api/member/tickets").json()["items"][0]["id"]
    odense_history = client.get(f"/api/member/tickets/{odense_ticket}/messages").json()["items"]
    assert [m["kind"] for m in odense_history] == ["form_notification"]

    # Næste udgående besked i tråden refererer til kundens svar.
    csrf = login_as(client, "esbjerg@danhostel.dk")
    follow_up = draft(client, csrf, ticket_id, kind="dialogue", subject="Opfølgning")
    send(client, csrf, ticket_id, follow_up["id"])
    reply_id = db.scalar(select(MailMessage.internet_message_id).where(MailMessage.direction == "inbound"))
    assert f"In-Reply-To: {reply_id}".encode() in transport.calls[-1][0]


def test_samme_afsender_med_to_sager_faar_svar_paa_den_rigtige(client, db, site_ids, transport):
    create_inquiry(client, site_ids, [ESBJERG])
    create_inquiry(client, site_ids, [ESBJERG])
    csrf = login_as(client, "esbjerg@danhostel.dk")
    db.expire_all()
    first, second = (str(t.id) for t in tickets_by_site(db)[ESBJERG])
    offer_first, offer_second = sent_offer(client, db, csrf, first), sent_offer(client, db, csrf, second)

    assert ingest(db, ESBJERG, reply_mime("kunde01@example.org", "esbjerg@example.org",
                                          offer_second.internet_message_id), uid=1).result == "linked"
    assert [m["direction"] for m in client.get(f"/api/member/tickets/{first}/messages").json()["items"]].count("incoming") == 0
    assert [m["direction"] for m in client.get(f"/api/member/tickets/{second}/messages").json()["items"]].count("incoming") == 1

    # Referencer til begge sager er tvetydige: intet placeres.
    both = f"{offer_first.internet_message_id} {offer_second.internet_message_id}"
    receipt = ingest(db, ESBJERG, reply_mime("kunde01@example.org", "esbjerg@example.org", both), uid=2)
    assert (receipt.result, receipt.reason_code, receipt.mail_message_id) == ("conflict", "ambiguous_reference", None)


def test_usikre_mails_bliver_kun_kvitteringer(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg
    offer = sent_offer(client, db, csrf, ticket_id)
    before = db.scalar(select(func.count()).select_from(MailMessage))
    cases = [
        (reply_mime("fremmed@example.org", "esbjerg@example.org", offer.internet_message_id), "unmatched", "sender_mismatch"),
        (reply_mime("kunde01@example.org", "esbjerg@example.org", None, subject="Re: [DH-000001]"), "unmatched", "no_known_reference"),
        (reply_mime("kunde01@example.org", "esbjerg@example.org", offer.internet_message_id, subject="Re: [DH-999999]"), "conflict", "reference_mismatch"),
        (b"From: kunde01@example.org\r\nMessage-ID: <html@x>\r\nIn-Reply-To: " + offer.internet_message_id.encode()
         + b"\r\nContent-Type: text/html\r\n\r\n<p>hej</p>\r\n", "unsupported", "no_text_part"),
    ]
    for uid, (raw, result, reason) in enumerate(cases, start=1):
        receipt = ingest(db, ESBJERG, raw, uid=uid)
        assert (receipt.result, receipt.reason_code) == (result, reason)
    # Svar sendt til et andet steds postkasse knyttes ikke.
    wrong = ingest(db, ODENSE, reply_mime("kunde01@example.org", "odense@example.org", offer.internet_message_id), uid=1)
    assert (wrong.result, wrong.reason_code) == ("conflict", "mailbox_mismatch")
    # For stor mail hentes ikke og bliver ikke et svar.
    s = site(db, ESBJERG)
    big = mail_service.ingest_fetched_mail(db, s, s.mailbox_address, 1, 99, None, 2_000_000)
    assert (big.result, big.reason_code) == ("unsupported", "too_large")
    assert db.scalar(select(func.count()).select_from(MailMessage)) == before  # ingen nye historikposter


def test_egen_formularmail_i_indbakken_bliver_ikke_et_kundesvar(client, db, esbjerg):
    form_mail = db.scalar(select(MailMessage))
    receipt = ingest(db, ESBJERG, form_mail.raw_mime, uid=1)
    assert receipt.result == "own_notification"
    assert db.scalar(select(func.count()).select_from(MailMessage).where(MailMessage.direction == "inbound")) == 0


def test_dublet_og_reset_skaber_ikke_dubletter(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg
    offer = sent_offer(client, db, csrf, ticket_id)
    raw = reply_mime("kunde01@example.org", "esbjerg@example.org", offer.internet_message_id, message_id="<svar@kunde>")
    assert ingest(db, ESBJERG, raw, uid=7).result == "linked"
    assert ingest(db, ESBJERG, raw, uid=7) is None  # samme IMAP-identitet behandles ikke igen

    # GreenMail nulstillet: ny UIDVALIDITY, samme mail igen → dublet, ingen ny historikpost.
    again = ingest(db, ESBJERG, raw, uid=1, uidvalidity=2)
    assert (again.result, again.reason_code) == ("linked", "duplicate")
    # Samme Message-ID med ændret indhold overskriver ikke historikken.
    changed = reply_mime("kunde01@example.org", "esbjerg@example.org", offer.internet_message_id,
                         message_id="<svar@kunde>", text="Ændret tekst")
    conflict = ingest(db, ESBJERG, changed, uid=2, uidvalidity=2)
    assert (conflict.result, conflict.reason_code) == ("conflict", "message_id_changed")
    inbound = db.scalars(select(MailMessage).where(MailMessage.direction == "inbound")).all()
    assert len(inbound) == 1 and "Tak, det lyder godt" in inbound[0].text_body
    assert db.scalar(select(func.count()).select_from(MailboxReceipt)) == 3


# --- Visningsstatus »Ny« / »Sendt tilbud« (styling-iterationen) -------------------------------


def test_offer_sent_skifter_kun_ved_sendt_tilbud_og_aendrer_ikke_tilstanden(client, db, esbjerg, transport):
    csrf, ticket_id = esbjerg

    def summary():
        return next(t for t in client.get("/api/member/tickets").json()["items"] if t["id"] == ticket_id)

    assert summary()["offer_sent"] is False
    # En kladde og et fejlet tilbud tæller ikke som sendt.
    m = draft(client, csrf, ticket_id)
    transport.outcome = SendOutcome("failed", "smtp_recipient_refused")
    send(client, csrf, ticket_id, m["id"])
    assert summary()["offer_sent"] is False
    # Dialog er ikke et tilbud.
    d = draft(client, csrf, ticket_id, kind="dialogue", subject="Spørgsmål")
    transport.outcome = SendOutcome("sent")
    send(client, csrf, ticket_id, d["id"])
    assert summary()["offer_sent"] is False

    send(client, csrf, ticket_id, m["id"])  # genforsøg lykkes
    assert summary()["offer_sent"] is True
    detail = client.get(f"/api/member/tickets/{ticket_id}").json()
    assert detail["offer_sent"] is True and detail["state"] == "open"  # tilstanden er uændret

    new = client.get("/api/member/tickets", params={"state": "open", "offer_sent": "false"}).json()
    offered = client.get("/api/member/tickets", params={"state": "open", "offer_sent": "true"}).json()
    assert (new["total"], offered["total"]) == (0, 1)

    # Hovedkontoret får ingen oplysning om tilbud.
    login_as(client, "hovedkontor@danhostel.dk")
    hq = client.get("/api/hq/inquiries").json()["items"][0]
    assert "offer_sent" not in str(hq) and {t["state"] for t in hq["tickets"]} == {"open"}
