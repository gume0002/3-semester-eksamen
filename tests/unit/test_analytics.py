"""Analysens tælleregler uden database (contracts/analytics.md, FR-022–023, SC-005)."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.services import analytics


def row(received_at, status, group_type="lejrskole", tickets=2, booking=None):
    """Én forespørgsel som repository-rækken ser ud. status: converted/closed/open/unknown."""
    open_t = {"open": 1}.get(status, 0)
    closed_t = {"closed": tickets, "open": tickets - 1}.get(status, tickets - 1 if status == "converted" else 0)
    return SimpleNamespace(
        received_at=received_at, group_type=group_type,
        first_confirmed_at=datetime(2026, 4, 3, tzinfo=timezone.utc) if status == "converted" else None,
        outcome_known=status != "unknown", tickets=tickets, open_tickets=open_t, closed_tickets=closed_t,
        booking_status=booking,
    )


@pytest.fixture
def rows(monkeypatch):
    data: list = []
    monkeypatch.setattr(analytics.repo, "inquiry_rows", lambda db, f, t, g: data)
    return data


MARCH = datetime(2026, 3, 10, 10, tzinfo=timezone.utc)


def test_seks_sags_fixture_giver_kontraktens_tal(rows):
    rows += [row(MARCH, "converted", booking="cancelled"), row(MARCH, "converted", booking="confirmed"),
             row(MARCH, "closed"), row(MARCH, "closed"), row(MARCH, "open"), row(MARCH, "unknown", tickets=1)]
    snap = analytics.compute(None, None, None, None)
    t = snap.totals
    assert (t.demand, t.converted, t.closed_without_booking, t.open, t.unknown, t.denominator) == (6, 2, 2, 1, 1, 4)
    assert t.conversion_rate == 0.5
    assert (t.active_bookings, t.cancelled_bookings) == (1, 1)
    assert snap.dataset_kind == "fictional_operational_demo"


def test_nulnaevner_giver_ingen_rate_og_alle_typer_faar_nulraekker(rows):
    rows += [row(MARCH, "open")]
    snap = analytics.compute(None, None, None, None)
    assert snap.totals.conversion_rate is None
    assert [b.group_type for b in snap.buckets] == ["lejrskole", "sport", "gruppe", "moede_og_kursus"]
    assert [b.counts.demand for b in snap.buckets] == [1, 0, 0, 0]
    assert all(b.counts.conversion_rate is None for b in snap.buckets)


def test_maaned_er_dansk_modtagelsesmaaned(rows):
    # 31. marts kl. 22:30 UTC er 1. april kl. 00:30 i København (sommertid).
    rows += [row(datetime(2026, 3, 31, 22, 30, tzinfo=timezone.utc), "converted"),
             row(datetime(2026, 3, 31, 21, 30, tzinfo=timezone.utc), "converted")]
    months = {b.received_month: b.counts.demand for b in analytics.compute(None, None, None, "lejrskole").buckets}
    assert months == {date(2026, 3, 1): 1, date(2026, 4, 1): 1}


def test_samlet_rate_er_sum_ikke_gennemsnit_af_maaneder(rows):
    rows += [row(MARCH, "converted"),
             *[row(datetime(2026, 5, 5, tzinfo=timezone.utc), "closed") for _ in range(3)]]
    snap = analytics.compute(None, None, None, "lejrskole")
    assert [b.counts.conversion_rate for b in snap.buckets] == [1.0, None, 0.0]  # marts, april (tom), maj
    assert snap.totals.conversion_rate == 0.25  # 1 / 4, ikke (100 % + 0 %) / 2


def test_valgt_periode_giver_alle_maaneder_selv_uden_data(rows):
    snap = analytics.compute(None, date(2026, 1, 15), date(2026, 3, 1), None)
    assert sorted({b.received_month for b in snap.buckets}) == [date(2026, 1, 1), date(2026, 2, 1)]
    assert len(snap.buckets) == 8 and snap.totals.demand == 0


def test_ugyldig_eller_for_lang_periode_afvises(rows):
    with pytest.raises(analytics.ValidationFailed):
        analytics.compute(None, date(2026, 3, 1), date(2026, 3, 1), None)
    with pytest.raises(analytics.ValidationFailed):
        analytics.compute(None, date(2000, 1, 1), date(2026, 1, 1), None)


def test_csv_er_rfc4180_og_kun_taellefelter(rows):
    rows += [row(MARCH, "converted"), row(MARCH, "closed"), row(MARCH, "open")]
    text = analytics.to_csv(analytics.compute(None, None, None, None))
    assert text.endswith("\r\n") and "\r\n" in text
    records = list(csv.DictReader(io.StringIO(text)))
    assert list(records[0]) == analytics.CSV_FIELDS
    lejr = records[0]
    assert (lejr["received_month"], lejr["demand"], lejr["denominator"], lejr["conversion_rate"]) == ("2026-03-01", "3", "2", "0.5")
    assert records[1]["conversion_rate"] == ""  # nulnævner → tom celle
    assert all(r["generated_at"].endswith("Z") and r["dataset_kind"] == "fictional_operational_demo" for r in records)
