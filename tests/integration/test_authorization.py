"""Login, session, logout, CSRF/origin og rollekontrol mod rigtig PostgreSQL (FR-018–020, KR-002).

Adgang til andre medlemssteders tickets testes i test_member_tickets.py, når ticket-endpoints findes (US2).
"""

import logging
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from conftest import DEMO_PASSWORD, TEST_ORIGIN, login_as

from app.api.dependencies import HeadOfficeActor, MemberActor
from app.data.models import AuthSession

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("login", ["esbjerg@danhostel.dk", "findes-ikke@danhostel.dk"])
def test_ugyldigt_login_afvises_med_samme_svar(client, login):
    res = client.post("/api/auth/login", json={"login": login, "password": "forkert"})
    assert res.status_code == 401
    assert res.json()["code"] == "invalid_credentials"
    assert "danhostel_session" not in res.cookies


def test_gyldigt_login_saetter_sikker_cookie_og_knytter_rolle_og_sted(client, site_ids):
    res = client.post("/api/auth/login", json={"login": "Esbjerg@Danhostel.dk", "password": DEMO_PASSWORD})
    assert res.status_code == 200
    body = res.json()
    assert body["actor"]["role"] == "member"
    assert body["actor"]["member_site_id"] == site_ids["Danhostel Esbjerg"]
    cookie = res.headers["set-cookie"]
    assert "danhostel_session=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Path=/" in cookie
    assert "Max-Age=28800" in cookie  # otte timer


def test_unicode_login_for_koebenhavn(client):
    res = client.post("/api/auth/login", json={"login": "københavn@danhostel.dk", "password": DEMO_PASSWORD})
    assert res.status_code == 200


def test_hovedkontor_har_ingen_medlemssted(client):
    login_as(client, "hovedkontor@danhostel.dk")
    actor = client.get("/api/auth/session").json()["actor"]
    assert actor["role"] == "head_office"
    assert actor["member_site_id"] is None


def test_session_kraever_login(client):
    res = client.get("/api/auth/session")
    assert res.status_code == 401
    assert set(res.json()) == {"code", "message", "request_id"}


def test_logout_kraever_csrf_og_ugyldiggoer_sessionen(client):
    csrf = login_as(client, "esbjerg@danhostel.dk")
    assert client.post("/api/auth/logout").status_code == 403  # mangler CSRF
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": "forkert"}).status_code == 403
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf, "Origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/api/auth/session").status_code == 401


def test_gammel_sessionscookie_virker_ikke_efter_logout(client):
    login_as(client, "esbjerg@danhostel.dk")
    old_cookie = client.cookies.get("danhostel_session")
    csrf = client.get("/api/auth/session").json()["csrf_token"]
    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    client.cookies.set("danhostel_session", old_cookie)
    assert client.get("/api/auth/session").status_code == 401


def test_udloebet_session_afvises(client, db):
    login_as(client, "esbjerg@danhostel.dk")
    db.execute(update(AuthSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db.commit()
    assert client.get("/api/auth/session").status_code == 401


def test_login_kraever_tilladt_origin_og_json(client):
    res = client.post("/api/auth/login", json={"login": "esbjerg@danhostel.dk", "password": DEMO_PASSWORD},
                      headers={"Origin": "http://evil.example"})
    assert res.status_code == 403
    res = client.post("/api/auth/login", data={"login": "esbjerg@danhostel.dk", "password": DEMO_PASSWORD})
    assert res.status_code == 422


def test_csrf_token_er_stabilt_paa_tvaers_af_faner(client):
    csrf = login_as(client, "esbjerg@danhostel.dk")
    assert client.get("/api/auth/session").json()["csrf_token"] == csrf


@pytest.fixture
def role_client(db):
    """App med to testendpoints, der kun bruger de rigtige rolle-dependencies."""
    from app.main import create_app

    app = create_app()

    @app.get("/test/member-only")
    def member_only(actor: MemberActor):
        return {"site": str(actor.member_site_id)}

    @app.get("/test/hq-only")
    def hq_only(actor: HeadOfficeActor):
        return {"ok": True}

    with TestClient(app, base_url=TEST_ORIGIN, headers={"Origin": TEST_ORIGIN}) as c:
        yield c


def test_forkert_rolle_giver_403(role_client):
    login_as(role_client, "esbjerg@danhostel.dk")
    assert role_client.get("/test/member-only").status_code == 200
    res = role_client.get("/test/hq-only")
    assert res.status_code == 403
    assert res.json()["code"] == "role_forbidden"

    login_as(role_client, "hovedkontor@danhostel.dk")
    assert role_client.get("/test/hq-only").status_code == 200
    assert role_client.get("/test/member-only").status_code == 403


def test_medlemssted_udledes_af_session_ikke_af_klientinput(role_client, site_ids):
    login_as(role_client, "esbjerg@danhostel.dk")
    res = role_client.get("/test/member-only", params={"member_site_id": site_ids["Danhostel Odense"]})
    assert res.json()["site"] == site_ids["Danhostel Esbjerg"]


def test_mislykket_login_logger_hverken_password_eller_login(client, caplog):
    caplog.set_level(logging.DEBUG)
    client.post("/api/auth/login", json={"login": "esbjerg@danhostel.dk", "password": "hemmelig-kode-987"})
    assert "hemmelig-kode-987" not in caplog.text
    assert "esbjerg@danhostel.dk" not in caplog.text
