"""Hovedkontorets overblik og dataadskillelse (US4, FR-017–020, SC-003–004, Constitution IV).

HQ ser forespørgsler, status pr. sted og bookingudfald – aldrig gruppenavne, kontaktfelter,
mail-/tilbudsindhold eller kalendere. Medlemmer har ingen adgang til HQ-endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import update

from conftest import inquiry_payload, login_as, new_key

from app.data.models import Inquiry

pytestmark = pytest.mark.integration

HQ = "hovedkontor@danhostel.dk"
ALLOWED_KEYS = {
    "items", "page", "page_size", "total",  # liste
    "id", "received_at", "group_type", "people", "arrival", "departure", "outcome", "tickets", "booking",
    "member_site_id", "ticket_id", "state", "close_reason", "status",
}
SECRET_TEXT = "Hemmeligt tilbud til kunden 4711"


def keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | set().union(*(keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(keys(v) for v in value)) if value else set()
    return set()


@pytest.fixture
def scenario(client, db, site_ids):
    """To forespørgsler: én booket hos Odense (med tilbud fra Esbjerg), én åben."""
    names = ["Danhostel Esbjerg", "Danhostel Odense"]
    booked = client.post("/api/public/inquiries", headers=new_key(), json=inquiry_payload(
        [site_ids[n] for n in names], group_name="Fiktiv Skole Hemmelig", leader_email="kunde02@example.org")).json()["id"]
    open_ = client.post("/api/public/inquiries", headers=new_key(), json=inquiry_payload(
        [site_ids["Danhostel Esbjerg"]], group_type="sport")).json()["id"]

    csrf = login_as(client, "esbjerg@danhostel.dk")
    esbjerg_ticket = next(t for t in client.get("/api/member/tickets").json()["items"] if t["group_type"] == "lejrskole")
    client.post(f"/api/member/tickets/{esbjerg_ticket['id']}/messages", headers={"X-CSRF-Token": csrf},
                json={"kind": "offer", "subject": "Tilbud", "text_body": SECRET_TEXT})

    csrf = login_as(client, "odense@danhostel.dk")
    ticket = client.get(f"/api/member/tickets/{client.get('/api/member/tickets').json()['items'][0]['id']}").json()
    res = client.put(f"/api/member/tickets/{ticket['id']}/booking", headers={"X-CSRF-Token": csrf}, json={
        "arrival": ticket["inquiry"]["arrival"], "departure": ticket["inquiry"]["departure"],
        "official_registration_confirmed": True, "expected_version": ticket["version"]})
    assert res.status_code == 201
    return {"booked": booked, "open": open_, "esbjerg_ticket": esbjerg_ticket["id"]}


def test_hq_ser_status_og_udfald_paa_tvaers(client, scenario, site_ids):
    login_as(client, HQ)
    data = client.get("/api/hq/inquiries").json()
    assert data["total"] == 2
    by_id = {q["id"]: q for q in data["items"]}
    booked = by_id[scenario["booked"]]
    assert booked["outcome"] == "converted"
    assert booked["booking"]["member_site_id"] == site_ids["Danhostel Odense"]
    assert booked["booking"]["status"] == "confirmed"
    states = {t["member_site_id"]: (t["state"], t["close_reason"]) for t in booked["tickets"]}
    assert states == {site_ids["Danhostel Odense"]: ("booked", None),
                      site_ids["Danhostel Esbjerg"]: ("closed_without_booking", "booked_elsewhere")}
    assert by_id[scenario["open"]]["outcome"] == "open" and by_id[scenario["open"]]["booking"] is None
    detail = client.get(f"/api/hq/inquiries/{scenario['booked']}").json()
    assert detail == booked


def test_hq_svar_indeholder_hverken_kontakt_mail_eller_tilbud(client, scenario):
    login_as(client, HQ)
    responses = [client.get("/api/hq/inquiries"), client.get(f"/api/hq/inquiries/{scenario['booked']}")]
    for res in responses:
        assert keys(res.json()) <= ALLOWED_KEYS, keys(res.json()) - ALLOWED_KEYS
        for forbidden in (SECRET_TEXT, "Fiktiv Skole Hemmelig", "kunde02@example.org", "Test Leder", "Testvej"):
            assert forbidden not in res.text


def test_hq_har_ingen_adgang_til_medlemmernes_mails_tickets_eller_kalender(client, scenario):
    login_as(client, HQ)
    ticket = scenario["esbjerg_ticket"]
    for path in ["/api/member/tickets", f"/api/member/tickets/{ticket}", f"/api/member/tickets/{ticket}/messages",
                 "/api/member/calendar?from=2027-01-01&to=2027-02-01"]:
        res = client.get(path)
        assert res.status_code == 403 and SECRET_TEXT not in res.text, path


def test_medlemmer_har_ingen_adgang_til_hq(client, scenario):
    login_as(client, "esbjerg@danhostel.dk")
    for path in ["/api/hq/inquiries", f"/api/hq/inquiries/{scenario['booked']}"]:
        res = client.get(path)
        assert res.status_code == 403 and res.json()["code"] == "role_forbidden"
    client.post("/api/auth/logout", headers={"X-CSRF-Token": client.get("/api/auth/session").json()["csrf_token"]})
    assert client.get("/api/hq/inquiries").status_code == 401


def test_ukendt_forespoergsel_giver_404(client, scenario):
    login_as(client, HQ)
    assert client.get(f"/api/hq/inquiries/{uuid.uuid4()}").status_code == 404


def test_filtre_bruger_dansk_lokal_dato_og_sideopdeling(client, db, scenario):
    # 1. juli 2026 kl. 22:30 UTC er 2. juli kl. 00:30 i København (sommertid).
    db.execute(update(Inquiry).where(Inquiry.id == uuid.UUID(scenario["open"]))
               .values(received_at=datetime(2026, 7, 1, 22, 30, tzinfo=timezone.utc)))
    db.commit()
    login_as(client, HQ)

    def ids(**params):
        return [q["id"] for q in client.get("/api/hq/inquiries", params=params).json()["items"]]

    assert ids(received_from="2026-07-02", received_to="2026-07-03") == [scenario["open"]]
    assert scenario["open"] not in ids(received_from="2026-07-01", received_to="2026-07-02")
    assert ids(group_type="sport") == [scenario["open"]]
    assert ids(group_type="lejrskole") == [scenario["booked"]]
    page = client.get("/api/hq/inquiries", params={"page": 2, "page_size": 1}).json()
    assert (page["total"], len(page["items"])) == (2, 1)
    bad = client.get("/api/hq/inquiries", params={"received_from": "2026-07-03", "received_to": "2026-07-02"})
    assert bad.status_code == 422
