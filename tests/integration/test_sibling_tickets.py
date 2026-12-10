"""SC-004 gennem GreenMail: én booking på tre søstertickets, bekræftelse til kundens postkasse.

Kunden modtager præcis én bookingbekræftelse fra det sted, der vandt. De to andre steders tickets
lukkes som »booket andetsteds«, og ingen af dem sender noget til kunden.
"""

from __future__ import annotations

import email
import imaplib
import os

import pytest

from conftest import inquiry_payload, login_as, new_key

from app.config import get_settings
from app.data.database import get_session_factory
from app.integrations.mail import SmtpTransport
from app.services import mail as mail_service

pytestmark = pytest.mark.integration

CUSTOMER = "kunde03@example.org"


def empty_customer_mailbox():
    """Ticketreferencer starter forfra efter DB-reset, så gamle mails fra tidligere kørsler fjernes."""
    s = get_settings()
    client = imaplib.IMAP4(s.imap_host, s.imap_port)
    client.login(CUSTOMER, s.mailbox_password)
    try:
        client.select("INBOX")
        if client.search(None, "ALL")[1][0]:
            client.store("1:*", "+FLAGS", r"\Deleted")
            client.expunge()
    finally:
        client.logout()


def customer_mails(reference):
    s = get_settings()
    client = imaplib.IMAP4(s.imap_host, s.imap_port)
    client.login(CUSTOMER, s.mailbox_password)
    try:
        client.select("INBOX", readonly=True)
        found = []
        for num in client.search(None, "ALL")[1][0].split():
            msg = email.message_from_bytes(client.fetch(num, "(RFC822)")[1][0][1])
            if reference in str(msg["Subject"]):
                found.append(msg)
        return found
    finally:
        client.logout()


def test_en_vinder_sender_en_bekraeftelse_til_kunden(client, db, site_ids):
    if not os.environ.get("SMTP_HOST"):
        pytest.skip("GreenMail er ikke konfigureret (kør i Docker-testprofilen)")
    s = get_settings()
    smtp = SmtpTransport(s.smtp_host, s.smtp_port, s.mail_timeout_seconds, s.mailbox_password)
    empty_customer_mailbox()
    names = ["Danhostel Esbjerg", "Danhostel Odense", "Danhostel Ribe"]
    payload = inquiry_payload([site_ids[n] for n in names], leader_email=CUSTOMER)
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    assert mail_service.send_pending_system_mails(get_session_factory(), smtp.send) == 3  # formularmails

    csrf = login_as(client, "odense@danhostel.dk")
    ticket = client.get(f"/api/member/tickets/{client.get('/api/member/tickets').json()['items'][0]['id']}").json()
    q = ticket["inquiry"]
    res = client.put(f"/api/member/tickets/{ticket['id']}/booking", headers={"X-CSRF-Token": csrf}, json={
        "arrival": q["arrival"], "departure": q["departure"], "official_registration_confirmed": True,
        "expected_version": ticket["version"]})
    assert res.status_code == 201
    assert mail_service.send_pending_system_mails(get_session_factory(), smtp.send) == 1  # kun bekræftelsen

    mails = customer_mails(ticket["reference"])
    assert len(mails) == 1
    confirmation = mails[0]
    assert confirmation["From"] == "odense@example.org"
    body = confirmation.get_payload(decode=True).decode()
    assert q["arrival"] in body and q["departure"] in body

    for login in ("esbjerg@danhostel.dk", "ribe@danhostel.dk"):
        login_as(client, login)
        sister = client.get("/api/member/tickets").json()["items"][0]
        assert sister["state"] == "closed_without_booking"
        assert customer_mails(sister["reference"]) == []
