"""Mailforretningsregler: oprettelse af formularmails og afsendelse af systemmails.

Mailstatus holdes adskilt fra ticket-/bookingstatus. Teksten gemmes altid før
afsendelse; SMTP sker uden for databasetransaktionen (efter commit).
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.models import FormSubmission, Inquiry, MailMessage, MemberSite, SendAttempt, Ticket
from app.data.repositories import mail as repo
from app.integrations.mail import OutgoingMail, SendOutcome, build_mime, new_message_id
from app.services.safe_logging import log_event

logger = logging.getLogger(__name__)

GROUP_TYPE_LABELS = {
    "lejrskole": "Lejrskole",
    "sport": "Sport",
    "gruppe": "Gruppe",
    "moede_og_kursus": "Møde og kursus",
}


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def form_notification_text(inquiry: Inquiry, ticket: Ticket, site: MemberSite) -> tuple[str, str]:
    """Emne og brødtekst for formularmailen til ét medlemssted."""
    subject = f"[{ticket.reference}] Ny gruppeforespørgsel – {GROUP_TYPE_LABELS[inquiry.group_type]}"
    alt = (
        f"{inquiry.alternative_arrival.isoformat()} – {inquiry.alternative_departure.isoformat()}"
        if inquiry.alternative_arrival and inquiry.alternative_departure
        else "Ikke angivet"
    )
    lines = [
        f"Ny gruppeforespørgsel til {site.name}",
        f"Ticket: {ticket.reference}",
        "",
        f"Gruppetype: {GROUP_TYPE_LABELS[inquiry.group_type]}",
        f"Gruppenavn: {inquiry.group_name}",
        f"Adresse: {inquiry.address}, {inquiry.postal_code} {inquiry.city}, {inquiry.country}",
        f"Telefon: {inquiry.phone}",
        f"Gruppeleder: {inquiry.leader_name}, mobil {inquiry.leader_mobile}, e-mail {inquiry.leader_email}",
        "",
        f"Antal personer i alt (inkl. ledere): {inquiry.people}",
        f"Mænd: {inquiry.men}  Kvinder: {inquiry.women}  Gruppeledere: {inquiry.group_leaders}",
        f"Ankomst: {inquiry.arrival.isoformat()}  Afrejse: {inquiry.departure.isoformat()}",
        f"Alternativ periode: {alt}",
        f"Forplejning: {inquiry.catering}",
        f"EAN: {inquiry.ean or 'Ikke angivet'}",
        f"Bemærkninger: {inquiry.comments or 'Ingen'}",
        "",
        "Svar kunden fra ticketen i Danhostels ticket management-system.",
    ]
    return subject, "\n".join(lines) + "\n"


def create_form_notification(
    db: Session, submission: FormSubmission, inquiry: Inquiry, ticket: Ticket, site: MemberSite
) -> MailMessage:
    """Gem den konkrete formularmail (præcise MIME-bytes) i samme transaktion som ticketen."""
    settings = get_settings()
    subject, body = form_notification_text(inquiry, ticket, site)
    outgoing = OutgoingMail(
        from_address=settings.form_sender,
        to_address=site.mailbox_address,
        reply_to=submission.customer_email,
        subject=subject,
        text_body=body,
    )
    message_id = new_message_id(settings.message_id_domain)
    raw = build_mime(outgoing, message_id)
    message = MailMessage(
        ticket_id=ticket.id,
        submission_id=submission.id,
        kind="form_notification",
        direction="outbound",
        internet_message_id=message_id,
        from_address=outgoing.from_address,
        to_address=outgoing.to_address,
        reply_to=outgoing.reply_to,
        subject=subject,
        text_body=body,
        raw_mime=raw,
        content_hash=_hash(raw),
        status="pending",
    )
    db.add(message)
    return message


Transport = Callable[[bytes, str, str], SendOutcome]


def recover_interrupted_sends(db: Session) -> int:
    """Kaldes ved workerstart: forsøg uden afslutning bliver "unknown" (ingen automatisk gensendelse)."""
    count = repo.mark_interrupted_attempts_unknown(db, datetime.now(timezone.utc))
    db.commit()
    if count:
        log_event(logger, "send_attempts_interrupted", count=count, level=logging.WARNING)
    return count


def send_pending_system_mails(session_factory: Callable[[], Session], send: Transport, limit: int = 20) -> int:
    """Første afsendelse af afventende systemmails (formularmails m.fl.).

    1) Claim: status → sending + aktivt SendAttempt, commit.
    2) SMTP uden åben transaktion.
    3) Gem resultatet. Fejl ét sted forhindrer ikke de øvrige mails.
    """
    with session_factory() as db:
        messages = repo.claim_pending_system_mails(db, limit)
        claimed: list[tuple] = []
        for message in messages:
            message.status = "sending"
            attempt = SendAttempt(mail_message_id=message.id, content_hash=message.content_hash)
            db.add(attempt)
            db.flush()
            claimed.append((message.id, attempt.id, message.raw_mime, message.from_address, message.to_address))
        db.commit()

    for message_id, attempt_id, raw, from_address, to_address in claimed:
        try:
            outcome = send(raw, from_address, to_address)
        except Exception:  # uventet fejl i transport: resultat ukendt, ingen retry
            outcome = SendOutcome("unknown", "transport_exception")
        with session_factory() as db:
            message = db.get(MailMessage, message_id)
            attempt = db.get(SendAttempt, attempt_id)
            now = datetime.now(timezone.utc)
            attempt.ended_at = now
            attempt.result = outcome.result
            attempt.transport_error_code = outcome.error_code
            message.status = outcome.result
            message.error_code = outcome.error_code
            if outcome.result == "sent":
                message.accepted_at = now
            db.commit()
        log_event(
            logger,
            "system_mail_send",
            message_id=message_id,
            status=outcome.result,
            error_code=outcome.error_code,
            level=logging.INFO if outcome.result == "sent" else logging.WARNING,
        )
    return len(claimed)
