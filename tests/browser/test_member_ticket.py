"""Browserforløb for medlemsstedet (US2): ticketliste, ticketdetalje, tilbud og kalender.

Kræver testprofilens web-stack (WEB_BASE_URL) og Playwright. Mail sendes til GreenMail.
"""

import os
import re

import pytest
from sqlalchemy import select

from conftest import inquiry_payload, new_key

from app.data.models import Ticket

pytestmark = [pytest.mark.browser, pytest.mark.integration]


@pytest.fixture
def page(db):
    base_url = os.environ.get("WEB_BASE_URL")
    if not base_url:
        pytest.skip("WEB_BASE_URL er ikke sat (kør i Docker-testprofilen)")
    playwright_api = pytest.importorskip("playwright.sync_api")
    with playwright_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(base_url=base_url)
        yield context.new_page()
        browser.close()


@pytest.fixture
def ticket(client, db, site_ids):
    payload = inquiry_payload([site_ids["Danhostel Esbjerg"], site_ids["Danhostel Odense"]],
                              group_name="Fiktiv Skole <script>alert(1)</script>")
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    db.expire_all()
    return db.scalars(select(Ticket).order_by(Ticket.reference)).first()


def login(page, user="esbjerg@danhostel.dk"):
    page.goto("/")
    page.fill("[name=login]", user)
    page.fill("[name=password]", os.environ.get("DEMO_ACCOUNT_PASSWORD", "1234"))
    page.get_by_role("button", name="Log ind").click()
    page.get_by_role("button", name="Log ud").wait_for()  # login er gennemført, før testen navigerer videre


def test_medlem_aabner_ticket_og_sender_tilbud(page, ticket):
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    login(page)
    page.get_by_role("link", name=ticket.reference).click()
    page.get_by_role("heading", name=f"Gruppeforespørgsel {ticket.reference}").wait_for()
    # Kundens tekst vises som tekst, ikke som HTML.
    page.get_by_text("Fiktiv Skole <script>alert(1)</script>").first.wait_for()

    page.select_option("select[name=kind]", "offer")
    page.fill("[name=subject]", "Tilbud på lejrskole")
    page.fill("[name=text_body]", "Vi kan tilbyde plads. <b>ikke fed</b>")
    page.get_by_role("button", name="Gem og send").click()
    offer = page.locator("article.message.out", has_text="Tilbud på lejrskole")
    offer.get_by_text("Sendt (modtaget af mailserveren)").wait_for(timeout=10_000)
    offer.get_by_text("<b>ikke fed</b>").wait_for()
    assert dialogs == []


def test_medlem_ser_tydeligt_fiktiv_demokalender(page, ticket):
    login(page)
    page.goto(f"/#/calendar?ticket={ticket.id}")
    page.get_by_text("Ingen kalenderkilde tilsluttet.").wait_for()
    page.get_by_text(re.compile("Ønsket periode .*: Ukendt")).wait_for()
    page.get_by_role("button", name="Forbind demokalender (fiktive data)").click()
    page.get_by_text(re.compile("FIKTIV demokalender tilsluttet")).wait_for()
    page.locator(".assessment").first.wait_for()
    # FullCalendar (lokalt medleveret) viser måneden med den ønskede periode.
    page.get_by_role("table", name=re.compile(r"\w+ \d{4}")).wait_for()
    page.locator(".calendar").get_by_text(re.compile(f"{ticket.reference}: ønsket periode")).first.wait_for()


def test_andet_medlem_kan_ikke_aabne_ticketen(page, ticket, site_ids):
    login(page, "aalborg@danhostel.dk")
    page.goto(f"/#/tickets/{ticket.id}")
    page.get_by_text("Gruppeforespørgslen findes ikke.").wait_for()


def test_standardtilbud_sendes_med_et_klik(page, ticket, db):
    """Standardtilbuddet udfyldes fra ticketen og sendes uden manuel indtastning (eksempelpriser, ingen prisberegning)."""
    from app.data.models import MailMessage

    login(page)
    page.goto(f"/#/tickets/{ticket.id}")
    page.get_by_role("button", name="Send standardtilbud").click()
    page.get_by_text(re.compile("Standardtilbuddet er sendt til kunde01@example.org")).wait_for(timeout=10_000)
    offer = page.locator("article.message.out", has_text="Tilbud på jeres ophold")
    offer.get_by_text("Sendt (modtaget af mailserveren)").wait_for(timeout=10_000)
    offer.get_by_text(re.compile("Standardtilbud \\(eksempelpriser\\)")).wait_for()
    page.locator(".card .toolbar .badge", has_text="Sendt tilbud").wait_for()

    db.expire_all()
    sent = db.query(MailMessage).filter(MailMessage.kind == "offer", MailMessage.ticket_id == ticket.id).one()
    assert sent.status == "sent" and sent.to_address == "kunde01@example.org"
    assert "Danhostel Esbjerg" in sent.text_body and "eksempelpriser" in sent.text_body
    assert sent.subject.startswith(f"[{ticket.reference}]")


def test_skriv_til_kunden_hopper_til_beskedfeltet(page, ticket):
    login(page)
    page.goto(f"/#/tickets/{ticket.id}")
    page.get_by_role("button", name="Skriv til kunden").click()
    page.wait_for_function("document.activeElement && document.activeElement.name === 'subject'")
