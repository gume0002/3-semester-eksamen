"""Én fælles analysetjeneste for HQ-dashboard og Tableau-CSV (US5, FR-022–023, contracts/analytics.md).

Regler:
- Tælleenhed er forespørgslen. Måned = modtagelsesmåned i Europe/Copenhagen (aldrig bookingdato).
- Status pr. forespørgsel udledes med samme regel som resten af systemet (`derive_inquiry_status`):
  converted (har første bekræftelse, også hvis senere aflyst) > unknown > closed_without_booking > open.
- demand = converted + closed_without_booking + open + unknown; denominator = converted + closed_without_booking.
- conversion_rate = converted / denominator, men None ved nævner 0 (»kan ikke beregnes«, ikke 0 %).
- Totaler beregnes som summer af tællere, aldrig som gennemsnit af månedsprocenter.
"""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.data.models import GROUP_TYPES, Inquiry
from app.data.repositories import analytics as repo
from app.services.bookings import derive_inquiry_status
from app.services.errors import ValidationFailed
from app.services.hq import COPENHAGEN, local_day_start

DATASET_KIND = "fictional_operational_demo"
MAX_MONTHS = 120
CSV_FIELDS = [
    "received_month", "group_type", "demand", "converted", "closed_without_booking", "open", "unknown",
    "denominator", "conversion_rate", "active_bookings", "cancelled_bookings", "generated_at", "dataset_kind",
]


@dataclass
class Counts:
    demand: int = 0
    converted: int = 0
    closed_without_booking: int = 0
    open: int = 0
    unknown: int = 0
    active_bookings: int = 0
    cancelled_bookings: int = 0

    @property
    def denominator(self) -> int:
        return self.converted + self.closed_without_booking

    @property
    def conversion_rate(self) -> float | None:
        return self.converted / self.denominator if self.denominator else None

    def add(self, other: "Counts") -> None:
        for key, value in asdict(other).items():
            setattr(self, key, getattr(self, key) + value)


@dataclass
class Bucket:
    received_month: date
    group_type: str
    counts: Counts = field(default_factory=Counts)


@dataclass(frozen=True)
class Snapshot:
    generated_at: datetime
    dataset_kind: str
    totals: Counts
    buckets: list[Bucket]


def _month(d: date) -> date:
    return d.replace(day=1)


def _next_month(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def _months_between(first: date, last: date) -> list[date]:
    months, current = [], _month(first)
    while current <= _month(last):
        months.append(current)
        current = _next_month(current)
    return months


def compute(db: Session, received_from: date | None, received_to: date | None, group_type: str | None) -> Snapshot:
    if received_from and received_to and received_to <= received_from:
        raise ValidationFailed("Til-datoen skal være efter fra-datoen", code="date_range_invalid")
    generated_at = datetime.now(timezone.utc)
    rows = repo.inquiry_rows(db, local_day_start(received_from), local_day_start(received_to), group_type)

    per_key: dict[tuple[date, str], Counts] = {}
    for r in rows:
        month = _month(r.received_at.astimezone(COPENHAGEN).date())
        # Samme statusregel som HQ-overblikket. Ticketstatusser rekonstrueres fra tællerne.
        states = ["open"] * r.open_tickets + ["closed_without_booking"] * r.closed_tickets
        states += ["other"] * (r.tickets - r.open_tickets - r.closed_tickets)
        status = derive_inquiry_status(Inquiry(first_confirmed_at=r.first_confirmed_at,
                                               outcome_known=r.outcome_known), states)
        c = per_key.setdefault((month, r.group_type), Counts())
        c.demand += 1
        setattr(c, status, getattr(c, status) + 1)
        if r.booking_status == "confirmed":
            c.active_bookings += 1
        elif r.booking_status == "cancelled":
            c.cancelled_bookings += 1

    # Valgte måneder: hele filterperioden, ellers perioden med data. Alle fire typer (nulrækker med).
    if received_from or received_to:
        first = received_from or min((m for m, _ in per_key), default=received_to)
        last = (received_to and date.fromordinal(received_to.toordinal() - 1)) or max((m for m, _ in per_key), default=first)
        months = _months_between(first, last)
        if len(months) > MAX_MONTHS:
            raise ValidationFailed(f"Perioden må højst være {MAX_MONTHS} måneder", code="date_range_too_long")
    else:
        # Uden filter: fra første til sidste måned med data, uden huller (sammenhængende tidsakse i Tableau).
        with_data = [m for m, _ in per_key]
        months = _months_between(min(with_data), max(with_data)) if with_data else []
    types = [group_type] if group_type else list(GROUP_TYPES)

    buckets = [Bucket(m, t, per_key.get((m, t), Counts())) for m in months for t in types]
    totals = Counts()
    for b in buckets:
        totals.add(b.counts)
    return Snapshot(generated_at, DATASET_KIND, totals, buckets)


def _rate_text(rate: float | None) -> str:
    if rate is None:
        return ""  # tom celle ved nulnævner
    return f"{rate:.6f}".rstrip("0").rstrip(".") if rate else "0"


def to_csv(snapshot: Snapshot) -> str:
    """RFC4180-kompatibel CSV (komma, CRLF, citering ved behov). Kun tællefelter – ingen persondata."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(CSV_FIELDS)
    generated = snapshot.generated_at.isoformat().replace("+00:00", "Z")
    for b in snapshot.buckets:
        c = b.counts
        writer.writerow([
            b.received_month.isoformat(), b.group_type, c.demand, c.converted, c.closed_without_booking, c.open,
            c.unknown, c.denominator, _rate_text(c.conversion_rate), c.active_bookings, c.cancelled_bookings,
            generated, snapshot.dataset_kind,
        ])
    return out.getvalue()
