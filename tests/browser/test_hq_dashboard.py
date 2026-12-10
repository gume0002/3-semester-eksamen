"""HQ-dashboard i browseren (US5, T052): kontraktens tal, nulnævner som tekst og friskhed ved fejl."""

import os
import re

import pytest

from app.demo import analytics_fixture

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


def test_dashboard_viser_fixturens_tal_og_markerer_gamle_data(page, db):
    analytics_fixture.load(db)
    page.goto("/")
    page.fill("[name=login]", "hovedkontor@danhostel.dk")
    page.fill("[name=password]", os.environ.get("DEMO_ACCOUNT_PASSWORD", "1234"))
    page.get_by_role("button", name="Log ind").click()
    page.get_by_role("link", name="Dashboard").click()

    page.locator(".tile", has_text="Konvertering").get_by_text("50 %").wait_for()
    page.locator(".tile", has_text="Konvertering").get_by_text("2 booket af 4 afgjorte").wait_for()
    page.get_by_text(re.compile(r"Opdateret kl\. .*fiktive driftsdata")).wait_for()
    assert page.locator("table.tickets td", has_text="Kan ikke beregnes").count() == 0  # tomme rækker skjult
    page.get_by_label(re.compile("Vis måneder og typer uden forespørgsler")).check()
    assert page.locator("table.tickets td", has_text="Kan ikke beregnes").count() >= 3  # typer uden afgjorte sager
    href = page.get_by_role("link", name="Hent CSV til Tableau").get_attribute("href")
    assert href.startswith("/api/hq/analytics.csv")

    # Når hentningen fejler, vises de gamle tal tydeligt som gamle.
    page.route("**/api/hq/dashboard*", lambda route: route.fulfill(status=503, content_type="application/json",
                                                                    body='{"code":"x","message":"Ikke tilgængelig","request_id":"00000000-0000-0000-0000-000000000000"}'))
    page.get_by_role("button", name="Opdatér").click()
    page.get_by_text(re.compile("Opdatering fejlede .*Viste tal er fra kl")).wait_for()
    assert "stale" in page.locator(".dashboard").get_attribute("class")
