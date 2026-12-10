"""Browserforløb for US3: registrér booking, se søsterticket lukket og bookingen i kalenderen."""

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
        yield browser.new_context(base_url=base_url).new_page()
        browser.close()


def login(page, user):
    page.goto("/")
    page.fill("[name=login]", user)
    page.fill("[name=password]", os.environ.get("DEMO_ACCOUNT_PASSWORD", "1234"))
    page.get_by_role("button", name="Log ind").click()


def test_booking_lukker_soesterticket_og_vises_i_kalenderen(page, client, db, site_ids):
    payload = inquiry_payload([site_ids["Danhostel Esbjerg"], site_ids["Danhostel Odense"]])
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    db.expire_all()
    esbjerg_ticket = db.scalars(select(Ticket).order_by(Ticket.reference)).first()

    login(page, "esbjerg@danhostel.dk")
    page.goto(f"/#/tickets/{esbjerg_ticket.id}")
    form = page.locator("form.outcome-form", has=page.get_by_role("heading", name="Registrér booking"))
    form.get_by_role("button", name="Registrér booking").click()
    # Uden bekræftelse af officiel registrering sendes intet (browserens required-felt).
    assert db.scalar(select(Ticket.state).where(Ticket.id == esbjerg_ticket.id)) == "open"
    form.get_by_label(re.compile("officielle bookingsystem")).check()
    form.get_by_role("button", name="Registrér booking").click()
    page.get_by_text("Bekræftet").wait_for()
    page.get_by_role("heading", name="Ret datoer").wait_for()

    page.goto(f"/#/calendar?ticket={esbjerg_ticket.id}")
    page.locator(".calendar").get_by_text(re.compile(f"{esbjerg_ticket.reference}: booket gruppe")).first.wait_for()

    page.get_by_role("button", name="Log ud").click()
    login(page, "odense@danhostel.dk")
    page.locator("table.tickets td", has_text="Afsluttet uden booking").wait_for()
