"""Dataadgang for indsendelser, forespørgsler og tickets."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.data.models import FormSubmission, Inquiry, Ticket


def get_submission_by_key(db: Session, key: uuid.UUID) -> FormSubmission | None:
    return db.scalar(select(FormSubmission).where(FormSubmission.idempotency_key == key))


def get_inquiry_by_submission(db: Session, submission_id: uuid.UUID) -> Inquiry | None:
    return db.scalar(select(Inquiry).where(Inquiry.submission_id == submission_id))


def count_tickets(db: Session, inquiry_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Ticket).where(Ticket.inquiry_id == inquiry_id)) or 0
