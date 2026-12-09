"""Dashboard og CSV giver samme tal for kontrolfixturen (US5, SC-005, FR-020, FR-022–024).

Fixturen oprettes gennem de almindelige services: seks fiktive forespørgsler i marts 2026, hver sendt
til to steder, med to konverterede (én booket i april og senere aflyst).
"""

from __future__ import annotations

import csv
import io

import pytest

from conftest import login_as

from app.demo import analytics_fixture

pytestmark = pytest.mark.integration

MARCH = {"received_from": "2026-03-01", "received_to": "2026-04-01"}


@pytest.fixture
def hq(client, db):
    assert analytics_fixture.load(db) == {"fixture_inquiries_created": 6}
    assert analytics_fixture.load(db) == {"fixture_inquiries_created": 0}  # idempotent
    login_as(client, "hovedkontor@danhostel.dk")
    return client


def csv_rows(res):
    return list(csv.DictReader(io.StringIO(res.content.decode("utf-8"))))


def test_dashboard_viser_kontraktens_tal_med_deduplikering(hq):
    data = hq.get("/api/hq/dashboard", params=MARCH).json()
    t = data["totals"]
    assert (t["demand"], t["converted"], t["closed_without_booking"], t["open"], t["unknown"]) == (6, 2, 2, 1, 1)
    assert (t["denominator"], t["conversion_rate"]) == (4, 0.5)
    assert (t["active_bookings"], t["cancelled_bookings"]) == (1, 1)
    assert data["dataset_kind"] == "fictional_operational_demo" and data["generated_at"]
    # 12 tickets, men 6 forespørgsler; bookingen fra april tæller i marts.
    lejr = next(b for b in data["buckets"] if b["group_type"] == "lejrskole")
    assert (lejr["received_month"], lejr["demand"]) == ("2026-03-01", 6)
    april = hq.get("/api/hq/dashboard", params={"received_from": "2026-04-01", "received_to": "2026-05-01"}).json()
    assert april["totals"]["demand"] == 0 and april["totals"]["conversion_rate"] is None


def test_csv_og_dashboard_er_identiske(hq):
    dashboard = hq.get("/api/hq/dashboard", params=MARCH).json()
    res = hq.get("/api/hq/analytics.csv", params=MARCH)
    assert res.status_code == 200
    assert res.headers["content-type"] == "text/csv; charset=utf-8"
    assert res.headers["content-disposition"].startswith('attachment; filename="danhostel-analyse-')
    rows = csv_rows(res)
    assert len(rows) == len(dashboard["buckets"]) == 4  # én måned × fire typer
    for row, bucket in zip(rows, dashboard["buckets"]):
        for key in ("received_month", "group_type"):
            assert row[key] == bucket[key]
        for key in ("demand", "converted", "closed_without_booking", "open", "unknown", "denominator",
                    "active_bookings", "cancelled_bookings"):
            assert int(row[key]) == bucket[key], key
        expected_rate = "" if bucket["conversion_rate"] is None else str(bucket["conversion_rate"])
        assert row["conversion_rate"] == expected_rate


def test_csv_indeholder_ingen_persondata(hq):
    text = hq.get("/api/hq/analytics.csv").content.decode("utf-8")
    for forbidden in (analytics_fixture.FIXTURE_NAME, "kunde01@example.org", "Fiktiv Leder", "Fiktivvej", "@"):
        assert forbidden not in text


def test_filtre_er_de_samme_som_dashboardets(hq):
    only_sport = csv_rows(hq.get("/api/hq/analytics.csv", params={**MARCH, "group_type": "sport"}))
    assert [(r["group_type"], r["demand"], r["conversion_rate"]) for r in only_sport] == [("sport", "0", "")]
    assert hq.get("/api/hq/analytics.csv", params={"received_from": "2026-04-01", "received_to": "2026-03-01"}).status_code == 422
    assert hq.get("/api/hq/dashboard", params={"received_from": "2026-04-01", "received_to": "2026-03-01"}).status_code == 422


def test_kun_hovedkontoret_har_adgang(client, db):
    login_as(client, "esbjerg@danhostel.dk")
    for path in ("/api/hq/dashboard", "/api/hq/analytics.csv"):
        res = client.get(path)
        assert res.status_code == 403 and res.json()["code"] == "role_forbidden"
    client.cookies.clear()
    assert client.get("/api/hq/analytics.csv").status_code == 401
