"""Browserforløb: kunden udfylder og sender formularen (FR-001–005, SC-001).

Kræver den kørende web-stack i testprofilen (WEB_BASE_URL) og Playwright/Chromium.
"""

import os
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.data.models import Inquiry, Ticket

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


def fill_valid_form(page):
    arrival = date.today() + timedelta(days=90)
    page.goto("/form.html")
    page.select_option("select[name=group_type]", "moede_og_kursus")
    for name, value in {
        "group_name": "Fiktiv Forening", "address": "Testvej 2", "postal_code": "5000", "city": "Odense",
        "phone": "+45 10 20 30 40", "leader_name": "Fiktiv Leder", "leader_mobile": "+45 20 30 40 50",
        "leader_email": "kunde02@example.org", "people": "12", "men": "5", "women": "5", "group_leaders": "2",
        "arrival": arrival.isoformat(), "departure": (arrival + timedelta(days=1)).isoformat(),
        "catering": "Morgenmad",
    }.items():
        page.fill(f"[name={name}]", value)


def test_kunden_sender_til_to_steder_og_faar_kvittering(page, db):
    fill_valid_form(page)
    page.get_by_label("Danhostel Esbjerg").check()
    page.get_by_label("Danhostel Ribe").check()
    page.get_by_role("button", name="Send forespørgsel").click()
    page.get_by_text("Forespørgslen er sendt til 2 steder.").wait_for()
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Inquiry)) == 1
    assert db.scalar(select(func.count()).select_from(Ticket)) == 2


def test_hoejst_tre_steder_kan_vaelges(page):
    fill_valid_form(page)
    for name in ["Danhostel Esbjerg", "Danhostel Ribe", "Danhostel Skagen"]:
        page.get_by_label(name).check()
    assert page.get_by_label("Danhostel Odense").is_disabled()
    page.get_by_text("3 af 3 valgt").wait_for()


def test_formularen_viser_fejl_uden_medlemsvalg(page, db):
    fill_valid_form(page)
    page.get_by_role("button", name="Send forespørgsel").click()
    page.get_by_text("Vælg mellem 1 og 3 Danhostels.").wait_for()
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Inquiry)) == 0
