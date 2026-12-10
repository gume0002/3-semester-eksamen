"""Medlemskalender og vejledende kapacitet via API'et (FR-008–009, FR-017, FR-020, SC-002).

Kapacitetsreglerne er unit-testet i tests/unit/test_calendar_capacity.py. Her testes adgang,
lag, demomarkering, tilslutning/frakobling og kildefejl gennem API'et.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from conftest import inquiry_payload, login_as, new_key

from app.api.dependencies import get_calendar_source
from app.data.models import MemberSite, Ticket
from app.integrations.demo_calendar import CalendarSourceError

pytestmark = pytest.mark.integration

ARRIVAL = date.today() + timedelta(days=30)
ALT = ARRIVAL + timedelta(days=14)


class ControlledSource:
    """Fiktiv kilde med fastlagte frie senge; kan sættes til at fejle."""

    def __init__(self, beds=100, fail=False):
        self.beds, self.fail = beds, fail

    def fetch(self, site_id, today):
        if self.fail:
            raise CalendarSourceError("source_unavailable")
        start = ARRIVAL - timedelta(days=5)
        return {
            "coverage_from": start.isoformat(),
            "coverage_to": (start + timedelta(days=12)).isoformat(),  # dækker primær, ikke alternativ
            "free_beds": {(start + timedelta(days=i)).isoformat(): self.beds for i in range(12)},
            "events": [{"id": "demo-1", "title": "Fiktiv skolelejr (demo)", "arrival": ARRIVAL.isoformat(),
                        "departure": (ARRIVAL + timedelta(days=1)).isoformat()}],
        }


@pytest.fixture
def source(client):
    controlled = ControlledSource()
    client.app.dependency_overrides[get_calendar_source] = lambda: controlled
    yield controlled
    client.app.dependency_overrides.clear()


@pytest.fixture
def ticket_id(client, db, site_ids):
    payload = inquiry_payload(
        [site_ids["Danhostel Esbjerg"]], people=25, arrival=ARRIVAL.isoformat(),
        departure=(ARRIVAL + timedelta(days=2)).isoformat(),
        alternative_arrival=ALT.isoformat(), alternative_departure=(ALT + timedelta(days=2)).isoformat(),
    )
    assert client.post("/api/public/inquiries", json=payload, headers=new_key()).status_code == 201
    return str(db.scalar(select(Ticket.id)))


def calendar(client, ticket_id=None):
    params = {"from": (ARRIVAL - timedelta(days=10)).isoformat(), "to": (ARRIVAL + timedelta(days=40)).isoformat()}
    if ticket_id:
        params["ticket_id"] = ticket_id
    res = client.get("/api/member/calendar", params=params)
    assert res.status_code == 200, res.text
    return res.json()


def by_period(data):
    return {a["period"]: (a["state"], a["reason"]) for a in data["availability"]}


def test_uden_tilslutning_vises_oenskede_datoer_og_kapaciteten_er_ukendt(client, ticket_id, source):
    login_as(client, "esbjerg@danhostel.dk")
    data = calendar(client, ticket_id)
    assert data["connection"] == {"connected": False, "is_demo": True, "snapshot_at": None,
                                  "valid_until": None, "source_error": None}
    assert {e["source"] for e in data["events"]} == {"requested_period", "alternative_period"}
    assert all(e["is_demo"] is False for e in data["events"])
    assert by_period(data) == {"primary": ("unknown", "not_connected"), "alternative": ("unknown", "not_connected")}


def test_demotilslutning_giver_mærkede_data_og_separat_vurdering_pr_periode(client, ticket_id, source):
    csrf = login_as(client, "esbjerg@danhostel.dk")
    conn = client.post("/api/member/calendar/demo-connection", headers={"X-CSRF-Token": csrf}).json()
    assert conn["connected"] and conn["is_demo"] and conn["source_error"] is None
    data = calendar(client, ticket_id)
    demo = [e for e in data["events"] if e["source"] == "demo_calendar"]
    assert demo and all(e["is_demo"] for e in demo)
    # Primær periode er dækket med nok senge; alternativ periode ligger uden for dækningen.
    assert by_period(data) == {"primary": ("sufficient", "enough_each_night"),
                               "alternative": ("unknown", "missing_coverage")}
    source.beds = 24  # én seng for lidt til 25 personer
    assert by_period(calendar(client, ticket_id))["primary"] == ("insufficient", "known_shortage")


def test_kildefejl_vises_og_giver_ukendt_uden_at_skjule_oenskede_datoer(client, ticket_id, source):
    csrf = login_as(client, "esbjerg@danhostel.dk")
    client.post("/api/member/calendar/demo-connection", headers={"X-CSRF-Token": csrf})
    source.fail = True
    data = calendar(client, ticket_id)
    assert data["connection"]["source_error"] == "source_unavailable"
    assert by_period(data)["primary"] == ("unknown", "source_error")
    assert "requested_period" in {e["source"] for e in data["events"]}
    refreshed = client.post("/api/member/calendar/demo-connection/refresh", headers={"X-CSRF-Token": csrf})
    assert refreshed.status_code == 200 and refreshed.json()["source_error"] == "source_unavailable"


def test_frakobling_og_refresh_uden_tilslutning(client, ticket_id, source):
    csrf = login_as(client, "esbjerg@danhostel.dk")
    h = {"X-CSRF-Token": csrf}
    assert client.post("/api/member/calendar/demo-connection/refresh", headers=h).status_code == 409
    client.post("/api/member/calendar/demo-connection", headers=h)
    assert client.delete("/api/member/calendar/demo-connection", headers=h).status_code == 204
    data = calendar(client, ticket_id)
    assert not data["connection"]["connected"]
    assert "demo_calendar" not in {e["source"] for e in data["events"]}
    assert client.post("/api/member/calendar/demo-connection").status_code == 403  # kræver CSRF


def test_kalender_er_kun_medlemmets_egen(client, db, ticket_id, source):
    # Odense kan ikke bruge Esbjergs ticket og ser ikke dens perioder.
    login_as(client, "odense@danhostel.dk")
    params = {"from": ARRIVAL.isoformat(), "to": (ARRIVAL + timedelta(days=5)).isoformat()}
    assert client.get("/api/member/calendar", params={**params, "ticket_id": ticket_id}).status_code == 404
    assert client.get("/api/member/calendar", params=params).json()["events"] == []
    # Uden ticket viser Esbjerg perioderne for sine åbne tickets, men ingen vurdering.
    login_as(client, "esbjerg@danhostel.dk")
    data = calendar(client)
    assert data["availability"] == [] and data["events"]
    # Ugyldigt interval afvises.
    bad = client.get("/api/member/calendar", params={"from": ARRIVAL.isoformat(), "to": ARRIVAL.isoformat()})
    assert bad.status_code == 422
