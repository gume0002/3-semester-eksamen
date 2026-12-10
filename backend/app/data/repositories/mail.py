"""Dataadgang for mails og afsendelsesforsøg."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.data.models import MailMessage, SendAttempt


def claim_pending_system_mails(db: Session, limit: int) -> list[MailMessage]:
    """Lås afventende systemmails. SKIP LOCKED gør det sikkert, hvis to processer kører."""
    return list(
        db.scalars(
            select(MailMessage)
            .where(MailMessage.status == "pending", MailMessage.direction == "outbound")
            .order_by(MailMessage.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )


def get_active_attempt(db: Session, message_id: uuid.UUID) -> SendAttempt | None:
    return db.scalar(
        select(SendAttempt).where(SendAttempt.mail_message_id == message_id, SendAttempt.ended_at.is_(None))
    )


def mark_interrupted_attempts_unknown(db: Session, now: datetime) -> int:
    """Forsøg uden afslutning stammer fra et nedbrud: resultatet kan ikke fastslås."""
    active = list(db.scalars(select(SendAttempt).where(SendAttempt.ended_at.is_(None))))
    for attempt in active:
        attempt.ended_at = now
        attempt.result = "unknown"
        attempt.transport_error_code = "interrupted"
    if active:
        db.execute(
            update(MailMessage)
            .where(MailMessage.id.in_([a.mail_message_id for a in active]), MailMessage.status == "sending")
            .values(status="unknown", error_code="interrupted")
        )
    return len(active)
