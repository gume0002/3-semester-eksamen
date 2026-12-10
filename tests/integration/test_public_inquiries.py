"""Offentlig formular: validering, atomisk oprettelse og idempotens (FR-001–006, SC-001)."""

import uuid

import pytest
from sqlalchemy import func, select, update

from conftest import inquiry_payload, new_key

from app.data.models import FormSubmission, Inquiry, MailMessage, MemberSite, Ticket

pytestmark = pytest.mark.integration


def counts(db):
    db.expire_all()
    return tuple(
        db.scalar(select(func.count()).select_from(m)) for m in (FormSubmission, Inquiry, Ticket, MailMessage)
    )


def pick(site_ids, n):
    return [site_ids[name] for name in sorted(site_ids)[:n]]


def test_medlemsliste_viser_kun_aktive_steder_uden_mailadresser(client, db, site_ids):
    sites = client.get("/api/public/member-sites").json()
    assert len(sites) == 50
    assert all(set(s) == {"id", "name"} for s in sites)

    db.execute(update(MemberSite).where(MemberSite.name == "Danhostel Esbjerg").values(active=False))
    db.commit()
    names = {s["name"] for s in client.get("/api/public/member-sites").json()}
    assert "Danhostel Esbjerg" not in names


@pytest.mark.parametrize("group_type", ["lejrskole", "sport", "gruppe", "moede_og_kursus"])
@pytest.mark.parametrize("site_count", [1, 2, 3])
def test_en_ticket_pr_valgt_sted_for_alle_gruppetyper(client, db, site_ids, group_type, site_count):
    chosen = pick(site_ids, site_count)
    res = client.post("/api/public/inquiries", json=inquiry_payload(chosen, group_type=group_type), headers=new_key())
    assert res.status_code == 201, res.text
    receipt = res.json()
    assert receipt["ticket_count"] == site_count

    tickets = list(db.scalars(select(Ticket).where(Ticket.inquiry_id == uuid.UUID(receipt["id"]))))
    assert sorted(str(t.member_site_id) for t in tickets) == sorted(chosen)
    assert all(t.state == "open" for t in tickets)
    assert len({t.reference for t in tickets}) == site_count
    assert db.scalar(select(Inquiry.group_type).where(Inquiry.id == uuid.UUID(receipt["id"]))) == group_type
    # Én konkret formularmail pr. ticket til stedets egen postkasse, med kunden som Reply-To.
    mails = list(db.scalars(select(MailMessage).where(MailMessage.ticket_id.in_([t.id for t in tickets]))))
    assert len(mails) == site_count
    assert all(m.kind == "form_notification" and m.status == "pending" for m in mails)
    assert all(m.reply_to == "kunde01@example.org" for m in mails)
    assert len({m.internet_message_id for m in mails}) == site_count
    assert len({m.to_address for m in mails}) == site_count


@pytest.mark.parametrize(
    "make_sites",
    [
        lambda ids: [],
        lambda ids: pick(ids, 4),
        lambda ids: [pick(ids, 1)[0]] * 2,
        lambda ids: [str(uuid.uuid4())],
    ],
    ids=["ingen", "fire", "gentaget", "ukendt"],
)
def test_ugyldigt_medlemsvalg_afvises_uden_delvise_poster(client, db, site_ids, make_sites):
    before = counts(db)
    res = client.post("/api/public/inquiries", json=inquiry_payload(make_sites(site_ids)), headers=new_key())
    assert res.status_code == 422
    assert counts(db) == before


def test_inaktivt_sted_kan_ikke_vaelges(client, db, site_ids):
    db.execute(update(MemberSite).where(MemberSite.name == "Danhostel Esbjerg").values(active=False))
    db.commit()
    res = client.post("/api/public/inquiries", json=inquiry_payload([site_ids["Danhostel Esbjerg"]]), headers=new_key())
    assert res.status_code == 422
    assert res.json()["code"] == "member_site_invalid"


@pytest.mark.parametrize(
    "overrides",
    [
        {"men": 20, "women": 10},
        {"group_leaders": 26},
        {"departure": "2020-01-01"},
        {"alternative_arrival": "2030-01-01"},
    ],
)
def test_forretningsregler_haandhaeves_i_backend(client, db, site_ids, overrides):
    before = counts(db)
    res = client.post("/api/public/inquiries", json=inquiry_payload(pick(site_ids, 2), **overrides), headers=new_key())
    assert res.status_code == 422
    assert counts(db) == before


def test_valgfrie_felter_kan_vaere_tomme_eller_udfyldt(client, db, site_ids):
    res = client.post(
        "/api/public/inquiries",
        json=inquiry_payload(pick(site_ids, 1), ean="", comments="", alternative_arrival="2031-05-01", alternative_departure="2031-05-03"),
        headers=new_key(),
    )
    assert res.status_code == 201
    inquiry = db.get(Inquiry, uuid.UUID(res.json()["id"]))
    assert inquiry.ean is None and inquiry.comments is None
    assert inquiry.alternative_arrival.isoformat() == "2031-05-01"


def test_samme_noegle_og_indhold_giver_samme_kvittering(client, db, site_ids):
    payload, key = inquiry_payload(pick(site_ids, 3)), new_key()
    first = client.post("/api/public/inquiries", json=payload, headers=key)
    second = client.post("/api/public/inquiries", json=payload, headers=key)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json() == second.json()
    assert counts(db)[2] == 3  # stadig kun tre tickets


def test_samme_noegle_med_andet_indhold_giver_409(client, db, site_ids):
    key = new_key()
    client.post("/api/public/inquiries", json=inquiry_payload(pick(site_ids, 1)), headers=key)
    res = client.post("/api/public/inquiries", json=inquiry_payload(pick(site_ids, 1), people=30), headers=key)
    assert res.status_code == 409
    assert res.json()["code"] == "idempotency_key_reused"


def test_samme_afsender_kan_have_to_separate_forespoergsler(client, db, site_ids):
    payload = inquiry_payload(pick(site_ids, 2))
    a = client.post("/api/public/inquiries", json=payload, headers=new_key()).json()
    b = client.post("/api/public/inquiries", json=payload, headers=new_key()).json()
    assert a["id"] != b["id"]
    refs = list(db.scalars(select(Ticket.reference)))
    assert len(refs) == 4 and len(set(refs)) == 4


def test_idempotensnoegle_og_origin_er_paakraevet(client, site_ids):
    payload = inquiry_payload(pick(site_ids, 1))
    assert client.post("/api/public/inquiries", json=payload).status_code == 422
    res = client.post("/api/public/inquiries", json=payload, headers={**new_key(), "Origin": "http://evil.example"})
    assert res.status_code == 403


def test_valideringsfejl_returnerer_ikke_indtastede_vaerdier(client, site_ids):
    res = client.post("/api/public/inquiries",
                      json=inquiry_payload(pick(site_ids, 1), leader_email="hemmelig-adresse"), headers=new_key())
    assert res.status_code == 422
    assert "hemmelig-adresse" not in res.text
    assert set(res.json()) == {"code", "message", "request_id"}


def test_samtidige_kald_med_samme_noegle_giver_en_forespoergsel(db, site_ids):
    """Regression: unik-constraint ved flush gav tidligere 500 ved samtidige gentagelser."""
    import threading
    from datetime import date

    from app.data.database import get_session_factory
    from app.services.inquiries import InquiryInput, submit_inquiry

    data = InquiryInput(
        group_type="sport", group_name="Samtidig", address="a", postal_code="1", city="c", country="DK",
        phone="1", leader_name="l", leader_mobile="2", leader_email="kunde03@example.org", people=2, men=1,
        women=1, group_leaders=0, arrival=date(2027, 1, 1), departure=date(2027, 1, 2), catering="x",
        member_site_ids=(uuid.UUID(pick(site_ids, 1)[0]),),
    )
    key, results, barrier = uuid.uuid4(), [], threading.Barrier(4)

    def run():
        with get_session_factory()() as session:
            barrier.wait()
            results.append(submit_inquiry(session, data, key))

    threads = [threading.Thread(target=run) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 4
    assert len({r.inquiry_id for r in results}) == 1
    assert sum(r.created for r in results) == 1
    assert counts(db)[:3] == (1, 1, 1)
