"""Sikker matchning af kundesvar (contracts/mail.md »Indgående svar og sammenhæng«, FR-011–012, SC-003)."""

import uuid

from app.integrations.mail import parse_mail
from app.services.mail_matching import TicketCandidate, decide, normalize_address

ESBJERG, ODENSE = uuid.uuid4(), uuid.uuid4()
TICKET_A, TICKET_B = uuid.uuid4(), uuid.uuid4()


def candidate(ticket=TICKET_A, site=ESBJERG, ref="DH-000001", email="kunde01@example.org"):
    return TicketCandidate(ticket_id=ticket, member_site_id=site, reference=ref, customer_email=email)


def test_svar_med_kendt_reference_fra_kunden_til_rette_postkasse_knyttes():
    d = decide(ESBJERG, "kunde01@example.org", "Re: [DH-000001] Tilbud", [candidate()])
    assert (d.result, d.ticket_id) == ("linked", TICKET_A)


def test_domaenet_normaliseres_men_lokalparten_bevares():
    assert normalize_address("Kunde01@EXAMPLE.org") == "Kunde01@example.org"
    assert decide(ESBJERG, "kunde01@EXAMPLE.ORG", "Re: tilbud", [candidate()]).result == "linked"
    # Lokalparten casefoldes ikke, og der antages ingen aliasregler (fx +tag).
    assert decide(ESBJERG, "Kunde01@example.org", "Re", [candidate()]).reason_code == "sender_mismatch"
    assert decide(ESBJERG, "kunde01+x@example.org", "Re", [candidate()]).reason_code == "sender_mismatch"


def test_uden_kendt_reference_knyttes_intet_heller_ikke_paa_emne_og_afsender():
    d = decide(ESBJERG, "kunde01@example.org", "Re: [DH-000001] Tilbud", [])
    assert (d.result, d.reason_code, d.ticket_id) == ("unmatched", "no_known_reference", None)


def test_samme_afsender_paa_to_sager_giver_konflikt_ved_referencer_til_begge():
    d = decide(ESBJERG, "kunde01@example.org", "Re", [candidate(), candidate(TICKET_B, ref="DH-000002")])
    assert (d.result, d.reason_code) == ("conflict", "ambiguous_reference")


def test_modstridende_ticketreference_i_emnet_giver_konflikt():
    d = decide(ESBJERG, "kunde01@example.org", "Re: [DH-000009] Tilbud", [candidate()])
    assert (d.result, d.reason_code) == ("conflict", "reference_mismatch")


def test_svar_i_et_andet_steds_postkasse_knyttes_ikke():
    d = decide(ODENSE, "kunde01@example.org", "Re", [candidate(site=ESBJERG)])
    assert (d.result, d.reason_code) == ("conflict", "mailbox_mismatch")


def test_fremmed_afsender_knyttes_ikke():
    d = decide(ESBJERG, "fremmed@example.org", "Re", [candidate()])
    assert (d.result, d.reason_code) == ("unmatched", "sender_mismatch")
    assert decide(ESBJERG, None, "Re", [candidate()]).reason_code == "sender_mismatch"


def test_parse_mail_finder_referencer_og_kun_tekstdelen():
    raw = (
        b"From: Kunde <kunde01@example.org>\r\nTo: esbjerg@example.org\r\nSubject: Re: tilbud\r\n"
        b"Message-ID: <svar1@example.org>\r\nIn-Reply-To: <tilbud1@demo>\r\n"
        b"References: <form1@demo> <tilbud1@demo>\r\nMIME-Version: 1.0\r\n"
        b"Content-Type: multipart/alternative; boundary=x\r\n\r\n"
        b"--x\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nTak for tilbuddet\r\n"
        b"--x\r\nContent-Type: text/html\r\n\r\n<b>Tak</b><script>x</script>\r\n--x--\r\n"
    )
    p = parse_mail(raw)
    assert p.message_id == "<svar1@example.org>"
    assert p.from_address == "kunde01@example.org"
    assert p.referenced_ids == ("<tilbud1@demo>", "<form1@demo>")
    assert p.text_body.strip() == "Tak for tilbuddet"


def test_html_only_mail_har_ingen_tekstdel():
    raw = b"From: kunde01@example.org\r\nSubject: x\r\nContent-Type: text/html\r\n\r\n<p>Hej</p>\r\n"
    assert parse_mail(raw).text_body is None
