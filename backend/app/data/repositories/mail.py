"""Dataadgang for mails og afsendelsesforsøg."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.data.models import MailboxReceipt, MailMessage, SendAttempt, Ticket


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


# --- US2: medlemmets mailhistorik --------------------------------------------------------


def list_for_ticket(db: Session, ticket_id: uuid.UUID, limit: int, offset: int) -> tuple[list[MailMessage], int]:
    total = db.scalar(select(func.count()).select_from(MailMessage).where(MailMessage.ticket_id == ticket_id)) or 0
    rows = db.scalars(
        select(MailMessage)
        .where(MailMessage.ticket_id == ticket_id)
        .order_by(MailMessage.created_at, MailMessage.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total


def lock_message(db: Session, ticket_id: uuid.UUID, message_id: uuid.UUID) -> MailMessage | None:
    return db.scalar(
        select(MailMessage)
        .where(MailMessage.id == message_id, MailMessage.ticket_id == ticket_id)
        .with_for_update()
    )


def latest_inbound(db: Session, ticket_id: uuid.UUID) -> MailMessage | None:
    return db.scalar(
        select(MailMessage)
        .where(MailMessage.ticket_id == ticket_id, MailMessage.direction == "inbound")
        .order_by(MailMessage.created_at.desc(), MailMessage.id.desc())
        .limit(1)
    )


# --- US2: indgående mails og IMAP-kvitteringer ---------------------------------------------


def last_uid(db: Session, mailbox: str, uidvalidity: int) -> int:
    return db.scalar(
        select(func.max(MailboxReceipt.uid)).where(
            MailboxReceipt.mailbox == mailbox, MailboxReceipt.uidvalidity == uidvalidity
        )
    ) or 0


def latest_uidvalidity(db: Session, mailbox: str) -> int | None:
    return db.scalar(
        select(MailboxReceipt.uidvalidity)
        .where(MailboxReceipt.mailbox == mailbox)
        .order_by(MailboxReceipt.received_at.desc())
        .limit(1)
    )


def receipt_exists(db: Session, mailbox: str, uidvalidity: int, uid: int) -> bool:
    return db.scalar(
        select(func.count()).select_from(MailboxReceipt).where(
            MailboxReceipt.mailbox == mailbox, MailboxReceipt.uidvalidity == uidvalidity, MailboxReceipt.uid == uid
        )
    ) > 0


def outbound_by_message_ids(db: Session, message_ids: list[str]) -> list[MailMessage]:
    if not message_ids:
        return []
    return list(
        db.scalars(
            select(MailMessage).where(
                MailMessage.direction == "outbound", MailMessage.internet_message_id.in_(message_ids)
            )
        )
    )


def inbound_in_site(db: Session, site_id: uuid.UUID, message_id: str) -> MailMessage | None:
    """Tidligere indlæst mail med samme Message-ID i samme steds tickets (dublet efter reset)."""
    return db.scalar(
        select(MailMessage)
        .join(Ticket, Ticket.id == MailMessage.ticket_id)
        .where(
            MailMessage.direction == "inbound",
            MailMessage.internet_message_id == message_id,
            Ticket.member_site_id == site_id,
        )
        .limit(1)
    )


def previous_receipt_for_message_id(db: Session, mailbox: str, message_id: str) -> MailboxReceipt | None:
    return db.scalar(
        select(MailboxReceipt)
        .where(MailboxReceipt.mailbox == mailbox, MailboxReceipt.internet_message_id == message_id)
        .order_by(MailboxReceipt.received_at)
        .limit(1)
    )
