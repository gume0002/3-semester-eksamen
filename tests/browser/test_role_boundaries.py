"""Rollegrænser i browseren (US4): HQ ser overblikket, men ingen mails, tilbud eller kalender."""

import os

import pytest

from conftest import inquiry_payload, login_as, new_key

pytestmark = [pytest.mark.browser, pytest.mark.integration]

SECRET_TEXT = "Hemmeligt tilbud 9876"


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


def test_hq_ser_overblik_men_ikke_dialog_eller_kalender(page, client, site_ids):
    payload = inquiry_payload([site_ids["Danhostel Esbjerg"], site_ids["Danhostel Odense"]], group_name="Fiktiv Gruppe X")
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    csrf = login_as(client, "esbjerg@danhostel.dk")
    ticket = client.get("/api/member/tickets").json()["items"][0]["id"]
    client.post(f"/api/member/tickets/{ticket}/messages", headers={"X-CSRF-Token": csrf},
                json={"kind": "offer", "subject": "Tilbud", "text_body": SECRET_TEXT})

    login(page, "hovedkontor@danhostel.dk")
    page.get_by_role("heading", name="Forespørgsler på tværs af medlemssteder").wait_for()
    page.get_by_text("Danhostel Esbjerg: Åben").wait_for()
    page.get_by_text("Danhostel Odense: Åben").wait_for()
    content = page.content()
    assert SECRET_TEXT not in content and "Fiktiv Gruppe X" not in content
    assert page.get_by_role("link", name="Kalender").count() == 0

    # Medlemmets skærme findes ikke for HQ, og direkte API-kald afvises.
    page.goto(f"/#/tickets/{ticket}")
    page.get_by_role("heading", name="Forespørgsler på tværs af medlemssteder").wait_for()
    status = page.evaluate(f"fetch('/api/member/tickets/{ticket}/messages').then(r => r.status)")
    assert status == 403


def test_medlem_kan_ikke_aabne_hq_overblikket(page):
    login(page, "esbjerg@danhostel.dk")
    page.goto("/#/hq")
    page.get_by_role("heading", name="Danhostel Esbjerg").wait_for()  # medlemmets egen forside
    assert page.evaluate("fetch('/api/hq/inquiries').then(r => r.status)") == 403
