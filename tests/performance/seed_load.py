"""Reproducerbar performancefixture til belastningsprøven (T060, KR-004).

Selve generatoren ligger i backend/app/demo/load_fixture.py, så den også kan køres i den almindelige
Docker-stak (`python -m app.demo seed --profile load`) og give data til HQ-dashboardet og Tableau-CSV'en.
Her samles det, belastningstesten skal bruge: 50 medlemskonti, én HQ-konto og 3.000 fiktive forespørgsler.
"""

from __future__ import annotations

from app.demo import load_fixture
from app.demo.seed import seed


def seed_load(db, inquiries: int = load_fixture.DEFAULT_INQUIRIES) -> dict[str, int]:
    """Demo-steder/-konti (idempotent) og belastningsfixturen. Overskriver ingen eksisterende sager."""
    return seed(db) | load_fixture.load(db, inquiries)
