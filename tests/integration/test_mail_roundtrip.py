"""Hele mailforløbet gennem GreenMail (SC-002–003, KR-002/005, contracts/mail.md »Acceptbevis«).

Formularmail → medlemmets tilbud via API og rigtig SMTP → kundens svar fra sin egen postkasse
(markeret som læst) → workerens IMAP-indlæsning → svaret står på den rette ticket inden for ti sekunder.
"""

from __future__ import annotations

import email
import imaplib
import os
import smtplib
import time
from email.message import EmailMessage

import pytest
from sqlalchemy import select

from conftest import inquiry_payload, login_as, new_key

from app.config import get_settings
from app.data.database import get_session_factory
from app.data.models import MailboxReceipt, MemberSite
from app.integrations.mail import ImapReader, SmtpTransport
from app.services import mail as mail_service

pytestmark = pytest.mark.integration

MAILBOXES = ["esbjerg@example.org", "odense@example.org", "kunde01@example.org"]


def imap(mailbox):
    s = get_settings()
    client = imaplib.IMAP4(s.imap_host, s.imap_port)
    client.login(mailbox, s.mailbox_password)
    return client


@pytest.fixture
def greenmail(db):
    if not os.environ.get("IMAP_HOST"):
        pytest.skip("GreenMail er ikke konfigureret (kør i Docker-testprofilen)")
    for mailbox in MAILBOXES:  # tomme postkasser, så tidligere tests ikke påvirker resultatet
        client = imap(mailbox)
        client.select("INBOX")
        if client.search(None, "ALL")[1][0]:
            client.store("1:*", "+FLAGS", r"\Deleted")
            client.expunge()
        client.logout()
    s = get_settings()
    return (SmtpTransport(s.smtp_host, s.smtp_port, s.mail_timeout_seconds, s.mailbox_password),
            ImapReader(s.imap_host, s.imap_port, s.mail_timeout_seconds, s.mailbox_password))


def fetch_one(mailbox, subject_part):
    client = imap(mailbox)
    try:
        client.select("INBOX", readonly=True)
        for num in client.search(None, "ALL")[1][0].split():
            msg = email.message_from_bytes(client.fetch(num, "(RFC822)")[1][0][1])
            if subject_part in str(msg["Subject"]):
                return msg
    finally:
        client.logout()
    return None


def test_tilbud_og_kundesvar_gennem_greenmail(client, db, site_ids, greenmail):
    smtp, reader = greenmail
    factory = get_session_factory()
    payload = inquiry_payload([site_ids["Danhostel Esbjerg"], site_ids["Danhostel Odense"]])
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    assert mail_service.send_pending_system_mails(factory, smtp.send) == 2

    # Medlemmet sender et tilbud fra ticketen (rigtig SMTP via API'ets standardtransport).
    csrf = login_as(client, "esbjerg@danhostel.dk")
    ticket = client.get("/api/member/tickets").json()["items"][0]
    draft = client.post(f"/api/member/tickets/{ticket['id']}/messages", headers={"X-CSRF-Token": csrf},
                        json={"kind": "offer", "subject": "Tilbud", "text_body": "Vi har plads til jer."}).json()
    sent = client.post(f"/api/member/tickets/{ticket['id']}/messages/{draft['id']}/send", headers={"X-CSRF-Token": csrf})
    assert sent.json()["status"] == "sent"

    # Kunden modtager tilbuddet i sin egen testpostkasse og svarer fra sit mailprogram.
    offer = fetch_one("kunde01@example.org", ticket["reference"])
    assert offer is not None and offer["From"] == "esbjerg@example.org"
    reply = EmailMessage()
    reply["From"] = "kunde01@example.org"
    reply["To"] = offer["From"]
    reply["Subject"] = f"Re: {offer['Subject']}"
    reply["Message-ID"] = "<svar-roundtrip@kunde.example.org>"
    reply["In-Reply-To"] = offer["Message-ID"]
    reply["References"] = offer["Message-ID"]
    reply.set_content("Tak – vi vil gerne booke.")
    s = get_settings()
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as server:
        server.send_message(reply)
    arrived = time.monotonic()

    # Kunden (eller medlemmet) har allerede læst svaret i sit mailprogram: det må ikke forhindre indlæsning.
    client_imap = imap("esbjerg@example.org")
    client_imap.select("INBOX")
    client_imap.store("1:*", "+FLAGS", r"\Seen")
    client_imap.logout()

    esbjerg_id = db.scalar(select(MemberSite.id).where(MemberSite.name == "Danhostel Esbjerg"))
    mail_service.poll_mailbox(factory, reader, esbjerg_id)
    history = client.get(f"/api/member/tickets/{ticket['id']}/messages").json()["items"]
    elapsed = time.monotonic() - arrived
    incoming = [m for m in history if m["direction"] == "incoming"]
    assert len(incoming) == 1 and "vi vil gerne booke" in incoming[0]["text_body"]
    assert elapsed < 10, f"Svaret blev synligt efter {elapsed:.1f} s"

    # Indbakken indeholder også stedets egen formularmail: den genkendes og bliver ikke et svar.
    db.expire_all()
    results = sorted(db.scalars(select(MailboxReceipt.result)).all())
    assert results == ["linked", "own_notification"]
    # En ny runde skaber ingen dubletter.
    assert mail_service.poll_mailbox(factory, reader, esbjerg_id) == 0

    # Hverken Odense eller hovedkontoret ser svaret.
    login_as(client, "odense@danhostel.dk")
    odense_ticket = client.get("/api/member/tickets").json()["items"][0]["id"]
    assert all(m["direction"] == "outgoing" for m in client.get(f"/api/member/tickets/{odense_ticket}/messages").json()["items"])
    login_as(client, "hovedkontor@danhostel.dk")
    assert client.get(f"/api/member/tickets/{ticket['id']}/messages").status_code == 403
