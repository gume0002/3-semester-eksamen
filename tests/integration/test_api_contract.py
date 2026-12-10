"""Runtime-API'et skal stemme med den dokumenterede kontrakt (Constitution: REST-API og dokumentation)."""

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration


def _contract() -> dict:
    for base in Path(__file__).resolve().parents:
        candidate = base / "specs" / "001-danhostel-gruppeforespoergsler" / "contracts" / "openapi.json"
        if candidate.exists():
            return json.loads(candidate.read_text())
    pytest.fail("contracts/openapi.json blev ikke fundet")


# Runtime-skemanavn → kontraktens skemanavn
SCHEMAS = {
    "InquiryCreate": "InquiryCreate",
    "InquiryReceiptOut": "InquiryReceipt",
    "MemberSiteOut": "MemberSite",
    "LoginIn": "Login",
    "SessionOut": "Session",
    "ActorOut": "Actor",
    "ErrorOut": "Error",
    # US2: samme navne som kontrakten
    **{name: name for name in [
        "TicketList", "TicketSummary", "TicketDetail", "MemberInquiry", "Booking", "MessageList", "Message",
        "MessageDraft", "MessageEdit", "Calendar", "CalendarConnection", "CalendarEvent", "Availability",
        # US3
        "CloseTicket", "BookingCreate", "BookingUpdate", "BookingCancel",
        # US4
        "HQInquiryList", "HQInquiry", "HQTicketStatus", "HQBooking",
        # US5
        "Dashboard", "AnalyticsCounts", "AnalyticsBucket",
    ]},
}


def test_implementerede_endpoints_findes_i_kontrakten_med_dokumenterede_statuskoder(client):
    runtime, contract = client.get("/openapi.json").json(), _contract()
    for path, operations in runtime["paths"].items():
        for method, op in operations.items():
            documented = contract["paths"].get(path, {}).get(method)
            assert documented, f"{method.upper()} {path} mangler i kontrakten"
            assert set(op["responses"]) <= set(documented["responses"]), f"{method.upper()} {path}"


def test_skemaer_har_samme_felter_og_afviser_ukendte_felter(client):
    runtime, contract = client.get("/openapi.json").json(), _contract()
    for runtime_name, contract_name in SCHEMAS.items():
        r = runtime["components"]["schemas"][runtime_name]
        c = contract["components"]["schemas"][contract_name]
        assert set(r["properties"]) == set(c["properties"]), runtime_name
        assert set(r.get("required", [])) == set(c.get("required", [])), runtime_name
        assert r.get("additionalProperties") is False, runtime_name


def test_autentificering_er_dokumenteret(client):
    runtime = client.get("/openapi.json").json()
    schemes = runtime["components"]["securitySchemes"]
    assert schemes["CookieSession"] == {**schemes["CookieSession"], "type": "apiKey", "in": "cookie", "name": "danhostel_session"}
    assert schemes["CSRFToken"] == {**schemes["CSRFToken"], "type": "apiKey", "in": "header", "name": "X-CSRF-Token"}
    logout = runtime["paths"]["/api/auth/logout"]["post"]
    assert {k for s in logout["security"] for k in s} == {"CookieSession", "CSRFToken"}
    assert "security" not in runtime["paths"]["/api/public/inquiries"]["post"]
