"""Logs må ikke indeholde mailtekst, adresser, passwords eller sessionsværdier (KR-001, T014)."""

import logging

import pytest

from app.services.safe_logging import log_event


@pytest.mark.parametrize("key", ["password", "login", "email", "text_body", "session", "csrf_token", "subject"])
def test_foelsomme_felter_kan_ikke_logges(key):
    with pytest.raises(ValueError):
        log_event(logging.getLogger("test"), "event", **{key: "hemmeligt"})


def test_tekniske_felter_kan_logges(caplog):
    caplog.set_level(logging.INFO)
    log_event(logging.getLogger("test"), "inquiry_created", inquiry_id="abc", ticket_count=3, status="sent")
    assert "inquiry_created" in caplog.text
    assert "ticket_count=3" in caplog.text
