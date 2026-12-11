"""Indsendelse og fordeling af gruppeforespørgsler (US1, FR-001–006).

Én accepteret indsendelse giver i én transaktion:
  FormSubmission (originalt snapshot) → Inquiry → én Ticket pr. valgt sted
  → én konkret formularmail pr. ticket (status "pending", sendes af mailworkeren).
Fejler noget, oprettes intet (ingen delvise poster).
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.data.models import FormSubmission, Inquiry, Ticket
from app.data.repositories import inquiries as repo
from app.data.repositories import member_sites as site_repo
from app.services import mail as mail_service
from app.services.errors import Conflict, ValidationFailed
from app.services.safe_logging import log_event

logger = logging.getLogger(__name__)

MIN_SITES = 1
MAX_SITES = 3


@dataclass(frozen=True)
class InquiryInput:
    """Formularens felter efter API-lagets formvalidering."""

    group_type: str
    group_name: str
    address: str
    postal_code: str
    city: str
    country: str
    phone: str
    leader_name: str
    leader_mobile: str
    leader_email: str
    people: int
    men: int
    women: int
    group_leaders: int
    arrival: date
    departure: date
    catering: str
    member_site_ids: tuple[uuid.UUID, ...]
    alternative_arrival: date | None = None
    alternative_departure: date | None = None
    ean: str | None = None
    comments: str | None = None

    def snapshot(self) -> dict:
        """JSON-venlig kopi af den validerede indsendelse (gemmes uændret)."""
        data = {k: getattr(self, k) for k in self.__dataclass_fields__}
        data["member_site_ids"] = [str(s) for s in self.member_site_ids]
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in data.items()}


@dataclass(frozen=True)
class Receipt:
    inquiry_id: uuid.UUID
    received_at: datetime
    ticket_count: int
    created: bool  # False = samme indsendelse gentaget (idempotens)


def check_business_rules(data: InquiryInput) -> list[str]:
    """Returnerer fejlkoder for regler, der ikke er overholdt. Tom liste = gyldig."""
    errors: list[str] = []
    if data.people < 1:
        errors.append("people_min_1")
    if min(data.men, data.women, data.group_leaders) < 0:
        errors.append("counts_negative")
    if data.group_leaders > data.people:
        errors.append("leaders_exceed_people")
    if data.men + data.women > data.people:
        errors.append("genders_exceed_people")
    if data.departure <= data.arrival:
        errors.append("stay_requires_night")
    alt_a, alt_d = data.alternative_arrival, data.alternative_departure
    if (alt_a is None) != (alt_d is None):
        errors.append("alternative_dates_incomplete")
    elif alt_a is not None and alt_d is not None and alt_d <= alt_a:
        errors.append("alternative_stay_requires_night")
    ids = data.member_site_ids
    if not MIN_SITES <= len(ids) <= MAX_SITES:
        errors.append("member_sites_count")
    if len(set(ids)) != len(ids):
        errors.append("member_sites_duplicate")
    return errors


def payload_hash(data: InquiryInput) -> str:
    canonical = json.dumps(data.snapshot(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _existing_receipt(db: Session, submission: FormSubmission, expected_hash: str) -> Receipt:
    if submission.payload_hash != expected_hash:
        raise Conflict(
            "Idempotensnøglen er allerede brugt til en anden indsendelse", code="idempotency_key_reused"
        )
    inquiry = repo.get_inquiry_by_submission(db, submission.id)
    assert inquiry is not None
    return Receipt(inquiry.id, inquiry.received_at, repo.count_tickets(db, inquiry.id), created=False)


def _create_inquiry_with_tickets(
    db: Session, data: InquiryInput, idempotency_key: uuid.UUID, p_hash: str, sites_by_id: dict,
    now: datetime,
) -> Inquiry:
    """Opretter indsendelse, forespørgsel, tickets og formularmails i den aktuelle transaktion (uden commit)."""
    snapshot = data.snapshot()
    submission = FormSubmission(
        idempotency_key=idempotency_key,
        payload_hash=p_hash,
        accepted_at=now,
        payload=snapshot,
        customer_email=data.leader_email,
    )
    db.add(submission)
    db.flush()

    fields = {k: v for k, v in snapshot.items() if k != "member_site_ids"}
    inquiry = Inquiry(
        submission_id=submission.id,
        received_at=now,
        outcome_known=True,
        **{k: getattr(data, k) for k in fields},
    )
    db.add(inquiry)
    db.flush()

    for site_id in data.member_site_ids:  # bevar kundens rækkefølge
        ticket = Ticket(inquiry_id=inquiry.id, member_site_id=site_id, state="open", created_at=now)
        db.add(ticket)
        db.flush()  # henter den databasegenererede reference
        mail_service.create_form_notification(db, submission, inquiry, ticket, sites_by_id[site_id])
    return inquiry


def submit_inquiry(db: Session, data: InquiryInput, idempotency_key: uuid.UUID, *,
                   at: datetime | None = None) -> Receipt:
    """`at` bruges kun af fiktive fixtures til historiske sager; API'et sender aldrig et tidspunkt."""
    errors = check_business_rules(data)
    if errors:
        raise ValidationFailed("Forespørgslen er ugyldig: " + ", ".join(errors), code=errors[0])

    p_hash = payload_hash(data)
    existing = repo.get_submission_by_key(db, idempotency_key)
    if existing is not None:
        return _existing_receipt(db, existing, p_hash)

    sites = site_repo.get_active_by_ids(db, data.member_site_ids)
    if len(sites) != len(data.member_site_ids):
        raise ValidationFailed("Et eller flere valgte medlemssteder er ugyldige", code="member_site_invalid")

    try:
        inquiry = _create_inquiry_with_tickets(db, data, idempotency_key, p_hash, {s.id: s for s in sites},
                                               at or datetime.now(timezone.utc))
        db.commit()
    except IntegrityError:
        # To samtidige kald med samme nøgle: den sidste rammer unik-constraint'en (ved flush eller commit)
        # og får i stedet kvitteringen for den indsendelse, der vandt.
        db.rollback()
        existing = repo.get_submission_by_key(db, idempotency_key)
        if existing is None:
            raise
        return _existing_receipt(db, existing, p_hash)

    log_event(logger, "inquiry_created", inquiry_id=inquiry.id, ticket_count=len(data.member_site_ids))
    return Receipt(inquiry.id, inquiry.received_at, len(data.member_site_ids), created=True)
