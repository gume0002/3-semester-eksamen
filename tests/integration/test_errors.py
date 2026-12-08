"""Fejlformat og dataminimering ved uventede fejl (T014, KR-001)."""

import logging

import pytest
from fastapi.testclient import TestClient

from conftest import TEST_ORIGIN

pytestmark = pytest.mark.integration


def test_uventet_fejl_giver_500_i_fast_format_uden_detaljer(db, caplog):
    from app.main import create_app

    app = create_app()

    @app.get("/test/boom")
    def boom():
        raise RuntimeError("Failing row contains (kunde01@example.org)")

    caplog.set_level(logging.DEBUG)
    # raise_server_exceptions=True (standard): testen fejler, hvis undtagelsen slipper ud til serveren,
    # som ellers ville logge hele stack tracen.
    with TestClient(app, base_url=TEST_ORIGIN) as c:
        res = c.get("/test/boom")
    assert res.status_code == 500
    body = res.json()
    assert body["code"] == "internal_error"
    assert res.headers["X-Request-ID"] == body["request_id"]
    assert "kunde01@example.org" not in res.text
    assert "kunde01@example.org" not in caplog.text
    assert "Traceback" not in caplog.text
    assert "unhandled_error" in caplog.text


def test_ukendt_sti_giver_json_fejl(client):
    res = client.get("/api/findes-ikke")
    assert res.status_code == 404
    assert set(res.json()) == {"code", "message", "request_id"}
