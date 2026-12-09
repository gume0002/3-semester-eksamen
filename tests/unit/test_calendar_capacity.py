"""Vejledende kapacitet (FR-008–009, SC-002): nætterne [ankomst, afrejse) og »ukendt« uden grundlag."""

from datetime import date, datetime, timedelta, timezone

from app.data.models import DemoCalendarConnection
from app.demo.calendar import COVERAGE_NIGHTS, build_snapshot
from app.services.calendar import assess

NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
A = date(2027, 2, 1)


def connection(free_beds, valid=True, error=None, connected=True):
    return DemoCalendarConnection(
        connected=connected,
        snapshot={"free_beds": {k.isoformat(): v for k, v in free_beds.items()}, "events": []},
        snapshot_at=NOW - timedelta(minutes=1),
        valid_until=NOW + (timedelta(minutes=4) if valid else -timedelta(seconds=1)),
        source_error=error,
    )


def nights(n, beds):
    return {A + timedelta(days=i): beds for i in range(n)}


def test_nok_senge_hver_nat_er_sufficient():
    a = assess(connection(nights(3, 30)), "primary", A, A + timedelta(days=3), 30, NOW)
    assert (a.state, a.reason) == ("sufficient", "enough_each_night")


def test_afrejsedagen_er_ikke_en_overnatning():
    beds = {**nights(2, 30), A + timedelta(days=2): 0}  # afrejsedagen har 0 senge
    assert assess(connection(beds), "primary", A, A + timedelta(days=2), 30, NOW).state == "sufficient"


def test_kendt_underskud_en_nat_er_insufficient():
    beds = {**nights(3, 30), A + timedelta(days=1): 29}
    a = assess(connection(beds), "primary", A, A + timedelta(days=3), 30, NOW)
    assert (a.state, a.reason) == ("insufficient", "known_shortage")


def test_manglende_nat_giver_ukendt():
    beds = nights(3, 30)
    del beds[A + timedelta(days=2)]
    a = assess(connection(beds), "primary", A, A + timedelta(days=3), 30, NOW)
    assert (a.state, a.reason) == ("unknown", "missing_coverage")


def test_ingen_tilslutning_udloebet_og_kildefejl_giver_ukendt():
    stay = (A, A + timedelta(days=1), 10)
    cases = {
        "not_connected": [None, connection(nights(1, 50), connected=False)],
        "expired": [connection(nights(1, 50), valid=False)],
        "source_error": [connection(nights(1, 50), error="source_unavailable")],
        "no_capacity_data": [connection({})],
    }
    for reason, connections in cases.items():
        for c in connections:
            a = assess(c, "primary", *stay, NOW)
            assert (a.state, a.reason) == ("unknown", reason)


def test_demofixture_er_deterministisk_og_tydeligt_fiktiv():
    import uuid

    site = uuid.uuid4()
    first, second = build_snapshot(site, A), build_snapshot(site, A)
    assert first == second
    assert len(first["free_beds"]) == COVERAGE_NIGHTS
    assert first["events"] and all("(demo)" in e["title"] for e in first["events"])
