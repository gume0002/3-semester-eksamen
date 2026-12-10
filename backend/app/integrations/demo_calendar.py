"""Adapter til den eneste kalenderkilde i leverancen: den interne, fiktive demokilde.

En rigtig PMS-/kalenderintegration findes ikke (ingen adgang til medlemmernes systemer).
Adapteren afgrænser kilden, så servicelaget kun kender `fetch` og `CalendarSourceError`.
"""

from __future__ import annotations

import uuid
from datetime import date

from app.demo.calendar import build_snapshot


class CalendarSourceError(RuntimeError):
    def __init__(self, code: str = "source_unavailable") -> None:
        super().__init__(code)
        self.code = code


class DemoCalendarSource:
    def fetch(self, site_id: uuid.UUID, today: date) -> dict:
        try:
            return build_snapshot(site_id, today)
        except Exception as exc:  # pragma: no cover - fixturefejl vises som kildefejl
            raise CalendarSourceError("source_unavailable") from exc
