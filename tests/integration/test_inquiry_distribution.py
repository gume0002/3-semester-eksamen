"""Formularmails når de valgte GreenMail-postkasser (FR-006, FR-012, SC-001, KR-002).

Kræver testprofilens GreenMail (SMTP_HOST/IMAP_HOST). Testen kalder mailworkerens
afsendelsesfunktion direkte, så resultatet ikke afhænger af en baggrundsproces.
"""

import email
import imaplib
import os
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from conftest import inquiry_payload, new_key

from app.config import get_settings
from app.data.database import get_session_factory
from app.data.models import MailMessage, MemberSite, SendAttempt, Ticket
from app.integrations.mail import SendOutcome, SmtpTransport
from app.services import mail as mail_service

pytestmark = pytest.mark.integration


@pytest.fixture
def smtp():
    if not os.environ.get("SMTP_HOST"):
        pytest.skip("GreenMail er ikke konfigureret (kør i Docker-testprofilen)")
    s = get_settings()
    return SmtpTransport(s.smtp_host, s.smtp_port, s.mail_timeout_seconds, s.mailbox_password)


def fetch_by_message_id(mailbox: str, message_id: str) -> list[email.message.Message]:
    s = get_settings()
    client = imaplib.IMAP4(s.imap_host, s.imap_port)
    try:
        client.login(mailbox, s.mailbox_password)
        client.select("INBOX", readonly=True)
        _, data = client.search(None, "HEADER", "Message-ID", message_id)
        found = []
        for num in data[0].split():
            _, parts = client.fetch(num, "(RFC822)")
            found.append(email.message_from_bytes(parts[0][1]))
        return found
    finally:
        client.logout()


def submit(client, site_ids, names):
    res = client.post("/api/public/inquiries", json=inquiry_payload([site_ids[n] for n in names]), headers=new_key())
    assert res.status_code == 201, res.text
    return uuid.UUID(res.json()["id"])


def test_hvert_valgt_sted_modtager_sin_egen_ticketmail(client, db, site_ids, smtp):
    names = ["Danhostel Esbjerg", "Danhostel Odense", "Danhostel Ribe"]
    inquiry_id = submit(client, site_ids, names)

    sent = mail_service.send_pending_system_mails(get_session_factory(), smtp.send)
    assert sent == 3

    db.expire_all()
    rows = db.execute(
        select(MailMessage, Ticket, MemberSite)
        .join(Ticket, Ticket.id == MailMessage.ticket_id)
        .join(MemberSite, MemberSite.id == Ticket.member_site_id)
        .where(Ticket.inquiry_id == inquiry_id)
    ).all()
    assert len(rows) == 3
    for message, ticket, site in rows:
        assert message.status == "sent" and message.accepted_at is not None
        received = fetch_by_message_id(site.mailbox_address, message.internet_message_id)
        assert len(received) == 1
        mail = received[0]
        assert ticket.reference in mail["Subject"]
        assert mail["Reply-To"] == "kunde01@example.org"
        assert mail["To"] == site.mailbox_address
        # De præcise bytes, der blev sendt, er gemt som kildebevis.
        assert message.raw_mime and message.content_hash

    # Et ikke-valgt sted har ikke fået mailen.
    other = db.scalar(select(MemberSite).where(MemberSite.name == "Danhostel Aalborg"))
    assert fetch_by_message_id(other.mailbox_address, rows[0][0].internet_message_id) == []


def test_fejl_hos_et_sted_stopper_ikke_de_andre(client, db, site_ids):
    names = ["Danhostel Esbjerg", "Danhostel Odense", "Danhostel Ribe"]
    submit(client, site_ids, names)
    failing = db.scalar(select(MemberSite.mailbox_address).where(MemberSite.name == "Danhostel Odense"))

    def fake_send(raw, from_address, to_address):
        return SendOutcome("failed", "smtp_recipient_refused") if to_address == failing else SendOutcome("sent")

    mail_service.send_pending_system_mails(get_session_factory(), fake_send)
    db.expire_all()
    statuses = {m.to_address: m.status for m in db.scalars(select(MailMessage))}
    assert statuses[failing] == "failed"
    assert sorted(v for k, v in statuses.items() if k != failing) == ["sent", "sent"]
    # Teksten er bevaret, og fejlen er gemt i et afsluttet forsøg.
    failed = db.scalar(select(MailMessage).where(MailMessage.to_address == failing))
    assert failed.text_body and failed.error_code == "smtp_recipient_refused"
    attempt = db.scalar(select(SendAttempt).where(SendAttempt.mail_message_id == failed.id))
    assert attempt.result == "failed" and attempt.ended_at is not None


def test_usikker_overdragelse_bliver_unknown_uden_gensendelse(client, db, site_ids):
    submit(client, site_ids, ["Danhostel Esbjerg"])
    calls = []

    def flaky_send(raw, from_address, to_address):
        calls.append(to_address)
        return SendOutcome("unknown", "smtp_interrupted")

    mail_service.send_pending_system_mails(get_session_factory(), flaky_send)
    mail_service.send_pending_system_mails(get_session_factory(), flaky_send)
    assert len(calls) == 1  # ingen automatisk retry
    db.expire_all()
    assert db.scalar(select(MailMessage.status)) == "unknown"


def test_afbrudt_afsendelse_markeres_unknown_ved_genstart(client, db, site_ids):
    submit(client, site_ids, ["Danhostel Esbjerg"])
    message = db.scalar(select(MailMessage))
    # Simulér nedbrud efter claim: status sending og et aktivt forsøg uden afslutning.
    message.status = "sending"
    db.add(SendAttempt(mail_message_id=message.id, content_hash=message.content_hash,
                       started_at=datetime.now(timezone.utc)))
    db.commit()

    assert mail_service.recover_interrupted_sends(db) == 1
    db.expire_all()
    assert db.get(MailMessage, message.id).status == "unknown"
    assert mail_service.send_pending_system_mails(get_session_factory(), lambda *a: SendOutcome("sent")) == 0


def test_smtp_forbindelsesfejl_er_kendt_fejl():
    transport = SmtpTransport("127.0.0.1", 1, timeout=1, password="x")
    assert transport.send(b"Subject: x\r\n\r\nx", "a@example.org", "b@example.org").result == "failed"
