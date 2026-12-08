"""Fælles testopsætning.

- Unit-tests kører uden database.
- Integrationstests kræver DATABASE_URL (testprofilens PostgreSQL) og springes ellers over.
- Alle testdata er fiktive. Databasen tømmes og demo-steder/-konti indlæses før hver integrationstest.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend" if (ROOT / "backend" / "app").exists() else ROOT
sys.path.insert(0, str(BACKEND))

# Sikre testværdier, hvis de ikke er sat (unit-tests uden .env.test).
os.environ.setdefault("SESSION_SECRET", "unit-test-secret-not-used-anywhere-else-0123456789")
os.environ.setdefault("ALLOWED_ORIGINS", "http://testserver")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("DEMO_ACCOUNT_PASSWORD", "1234")

TEST_ORIGIN = "http://testserver"
DEMO_PASSWORD = os.environ["DEMO_ACCOUNT_PASSWORD"]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--run-performance", action="store_true", help="Kør belastningstests")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-performance"):
        return
    skip = pytest.mark.skip(reason="Kræver --run-performance")
    for item in items:
        if "performance" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def migrated_engine():
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("DATABASE_URL er ikke sat (integrationstest kører i Docker-testprofilen)")
    from alembic import command
    from alembic.config import Config

    from app.data.database import get_engine

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(cfg, "head")
    return get_engine()


@pytest.fixture
def db(migrated_engine):
    """Tom database med fiktive demo-steder og -konti."""
    from app.data.database import get_session_factory
    from app.demo.seed import reset

    with get_session_factory()() as session:
        reset(session)
        yield session


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(), base_url=TEST_ORIGIN, headers={"Origin": TEST_ORIGIN}) as c:
        yield c


def login_as(client, login: str, password: str = DEMO_PASSWORD) -> str:
    """Log ind og returnér CSRF-token. Cookien gemmes i klienten."""
    res = client.post("/api/auth/login", json={"login": login, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["csrf_token"]


@pytest.fixture
def site_ids(client) -> dict[str, str]:
    """Medlemssteders ID'er efter navn, fx site_ids['Danhostel Esbjerg']."""
    return {s["name"]: s["id"] for s in client.get("/api/public/member-sites").json()}


def inquiry_payload(member_site_ids: list[str], **overrides) -> dict:
    """Gyldig, fiktiv forespørgsel. Felter kan overskrives pr. test."""
    arrival = date.today() + timedelta(days=60)
    payload = {
        "group_type": "lejrskole",
        "group_name": "Testskolen 7.A (fiktiv)",
        "address": "Testvej 1",
        "postal_code": "6700",
        "city": "Esbjerg",
        "country": "Danmark",
        "phone": "+45 11 22 33 44",
        "leader_name": "Test Leder",
        "leader_mobile": "+45 55 66 77 88",
        "leader_email": "kunde01@example.org",
        "people": 25,
        "men": 12,
        "women": 11,
        "group_leaders": 2,
        "arrival": arrival.isoformat(),
        "departure": (arrival + timedelta(days=2)).isoformat(),
        "catering": "Helpension",
        "member_site_ids": member_site_ids,
    }
    payload.update(overrides)
    return payload


def new_key() -> dict[str, str]:
    return {"Idempotency-Key": str(uuid.uuid4())}
