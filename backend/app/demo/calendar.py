"""Deterministisk, FIKTIV kalender- og kapacitetsfixture til demotilslutningen (FR-008–009).

Ingen forbindelse til medlemmernes rigtige bookingsystemer. Samme sted og dato giver altid
samme tal, så demonstration og tests kan gentages. Dækningen er begrænset (180 nætter), så
perioder længere ude giver »ukendt« (manglende dækning).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, timedelta

COVERAGE_NIGHTS = 180
EVENT_TITLES = (
    "Fiktiv skolelejr (demo)",
    "Fiktiv sportsklub (demo)",
    "Fiktivt kursus (demo)",
    "Fiktiv familiefest (demo)",
)


def _number(site_id: uuid.UUID, key: str, modulo: int) -> int:
    digest = hashlib.sha256(f"{site_id}:{key}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % modulo


def build_snapshot(site_id: uuid.UUID, today: date) -> dict:
    """Frie senge pr. nat i [today, today + 180) og nogle fiktive begivenheder."""
    free_beds: dict[str, int] = {}
    for offset in range(COVERAGE_NIGHTS):
        night = today + timedelta(days=offset)
        busy_weekend = night.weekday() in (4, 5)
        base = 10 if busy_weekend else 45
        free_beds[night.isoformat()] = base + _number(site_id, night.isoformat(), 40)
    events = []
    for offset in range(3, COVERAGE_NIGHTS, 11):
        start = today + timedelta(days=offset + _number(site_id, f"event-start-{offset}", 4))
        nights = 1 + _number(site_id, f"event-len-{offset}", 3)
        events.append({
            "id": f"demo-{start.isoformat()}",
            "title": EVENT_TITLES[_number(site_id, f"event-title-{offset}", len(EVENT_TITLES))],
            "arrival": start.isoformat(),
            "departure": (start + timedelta(days=nights)).isoformat(),
        })
    return {
        "coverage_from": today.isoformat(),
        "coverage_to": (today + timedelta(days=COVERAGE_NIGHTS)).isoformat(),
        "free_beds": free_beds,
        "events": events,
    }
