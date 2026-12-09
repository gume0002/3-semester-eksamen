"""Dataadgang for tickets. Alle opslag er afgrænset til ét medlemssted."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.data.models import FormSubmission, Inquiry, MailMessage, Ticket


def _form_mail_status():
    return (
        select(MailMessage.status)
        .where(MailMessage.ticket_id == Ticket.id, MailMessage.kind == "form_notification")
        .order_by(MailMessage.created_at)
        .limit(1)
        .scalar_subquery()
    )


def _own(site_id: uuid.UUID, state: str | None) -> Select:
    query = select(Ticket, Inquiry, _form_mail_status().label("source_mail_status")).join(
        Inquiry, Inquiry.id == Ticket.inquiry_id
    ).where(Ticket.member_site_id == site_id)
    if state:
        query = query.where(Ticket.state == state)
    return query


def list_for_site(
    db: Session, site_id: uuid.UUID, state: str | None, limit: int, offset: int
) -> tuple[list[tuple[Ticket, Inquiry, str]], int]:
    total = db.scalar(
        select(func.count()).select_from(Ticket).where(
            Ticket.member_site_id == site_id, *([Ticket.state == state] if state else [])
        )
    ) or 0
    rows = db.execute(
        _own(site_id, state).order_by(Ticket.created_at.desc(), Ticket.id).limit(limit).offset(offset)
    ).all()
    return [tuple(r) for r in rows], total


def get_for_site(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID) -> tuple[Ticket, Inquiry, str] | None:
    row = db.execute(_own(site_id, None).where(Ticket.id == ticket_id)).first()
    return tuple(row) if row else None


def lock_for_site(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID) -> Ticket | None:
    return db.scalar(
        select(Ticket).where(Ticket.id == ticket_id, Ticket.member_site_id == site_id).with_for_update()
    )


def customer_email(db: Session, ticket_id: uuid.UUID) -> str | None:
    """Kundeadressen fra den validerede formularindsendelse bag ticketen."""
    return db.scalar(
        select(FormSubmission.customer_email)
        .join(Inquiry, Inquiry.submission_id == FormSubmission.id)
        .join(Ticket, Ticket.inquiry_id == Inquiry.id)
        .where(Ticket.id == ticket_id)
    )


def open_periods_for_site(
    db: Session, site_id: uuid.UUID, start: date, end: date
) -> list[tuple[Ticket, Inquiry]]:
    """Åbne tickets, hvis primære ønskede periode overlapper [start, end)."""
    rows = db.execute(
        select(Ticket, Inquiry)
        .join(Inquiry, Inquiry.id == Ticket.inquiry_id)
        .where(
            Ticket.member_site_id == site_id,
            Ticket.state == "open",
            Inquiry.arrival < end,
            Inquiry.departure > start,
        )
        .order_by(Inquiry.arrival, Ticket.id)
    ).all()
    return [tuple(r) for r in rows]
