"""Mailforretningsregler: formularmails, medlemmets dialog, afsendelse og indlæsning af kundesvar.

Mailstatus holdes adskilt fra ticket-/bookingstatus. Teksten gemmes altid før
afsendelse; SMTP sker uden for databasetransaktionen (efter commit).
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.models import (
    Booking,
    FormSubmission,
    Inquiry,
    MailboxReceipt,
    MailMessage,
    MemberSite,
    SendAttempt,
    Ticket,
)
from app.data.repositories import mail as repo
from app.data.repositories import tickets as ticket_repo
from app.data.repositories.bookings import confirmation_for as booking_repo_confirmation
from app.integrations.mail import OutgoingMail, SendOutcome, build_mime, new_message_id, parse_mail
from app.services import mail_matching as matching
from app.services.errors import Conflict, NotFound, ValidationFailed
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
        f"Forespørgselsnummer: {ticket.reference}",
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
        "Svar kunden fra gruppeforespørgslen i Danhostels system til gruppeforespørgsler.",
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
            if _confirmation_is_stale(db, message):
                # Kontrol før første afsendelse: aflyst/ændret booking → kendt forældet, sendes ikke.
                message.status, message.error_code = "failed", "stale_booking"
                continue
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
            _finish_attempt(db, message_id, attempt_id, outcome)
    return len(claimed)


# --- US2: medlemmets kladder, afsendelse og manuelt genforsøg ------------------------------

MEMBER_KINDS = ("offer", "rejection", "dialogue")
SYSTEM_KINDS = ("form_notification", "booking_confirmation")
MAX_SUBJECT = 200
MAX_BODY = 32_000


def _text_hash(subject: str, body: str) -> str:
    return _hash(f"{subject}\n\n{body}".encode())


def _subject_with_reference(subject: str, reference: str) -> str:
    """Kundevendte mails har altid ticketreferencen i emnet."""
    subject = subject.strip()
    return subject if reference in subject else f"[{reference}] {subject}"


def _check_lengths(subject: str, body: str) -> None:
    if not subject.strip() or not body.strip():
        raise ValidationFailed("Emne og tekst skal udfyldes", code="message_empty")
    if len(subject) > MAX_SUBJECT or len(body) > MAX_BODY:
        raise ValidationFailed("Emne eller tekst er for lang", code="message_too_long")
    if any(ch in subject for ch in "\r\n\x00"):
        # Linjeskift i emnet kunne ellers bruges til at indsætte egne mailheaders.
        raise ValidationFailed("Emnet må ikke indeholde linjeskift", code="message_subject_invalid")


def _own_ticket(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID) -> Ticket:
    ticket = ticket_repo.lock_for_site(db, site_id, ticket_id)
    if ticket is None:  # findes ikke ELLER tilhører et andet sted: samme svar
        raise NotFound("Gruppeforespørgslen findes ikke", code="ticket_not_found")
    return ticket


def create_draft(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, kind: str, subject: str, body: str) -> MailMessage:
    if kind not in MEMBER_KINDS:
        raise ValidationFailed("Ugyldig beskedtype", code="message_kind_invalid")
    _check_lengths(subject, body)
    ticket = _own_ticket(db, site_id, ticket_id)
    site = db.get(MemberSite, site_id)
    customer = ticket_repo.customer_email(db, ticket.id)
    # Modtager og afsender bestemmes af ticket og konfiguration – aldrig af klienten.
    subject = _subject_with_reference(subject, ticket.reference)
    message = MailMessage(
        ticket_id=ticket.id,
        kind=kind,
        direction="outbound",
        from_address=site.mailbox_address,
        to_address=customer,
        subject=subject,
        text_body=body,
        content_hash=_text_hash(subject, body),
        status="draft",
    )
    db.add(message)
    db.commit()
    log_event(logger, "message_draft_created", message_id=message.id, ticket_id=ticket.id, message_kind=kind)
    return message


def edit_draft(
    db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, message_id: uuid.UUID, subject: str, body: str
) -> MailMessage:
    _check_lengths(subject, body)
    ticket = _own_ticket(db, site_id, ticket_id)
    message = repo.lock_message(db, ticket.id, message_id)
    if message is None:
        raise NotFound("Beskeden findes ikke", code="message_not_found")
    if message.kind not in MEMBER_KINDS or message.direction != "outbound":
        raise Conflict("Systemmails og modtagne mails kan ikke redigeres", code="message_not_editable")
    if message.status not in ("draft", "failed"):
        raise Conflict("Kun kladder og kendt fejlede beskeder kan redigeres", code="message_not_editable")
    subject = _subject_with_reference(subject, ticket.reference)
    # Rettelse efter kendt fejl: nye MIME-bytes og nyt Message-ID ved næste afsendelse.
    # Tidligere forsøg bevarer deres indholdshash i send_attempts.
    message.subject = subject
    message.text_body = body
    message.content_hash = _text_hash(subject, body)
    message.raw_mime = None
    message.internet_message_id = None
    message.status = "draft"
    message.error_code = None
    db.commit()
    log_event(logger, "message_draft_edited", message_id=message.id, ticket_id=ticket.id)
    return message


def _prepare_mime(db: Session, message: MailMessage) -> None:
    """Dan de præcise bytes én gang før første forsøg (og igen efter en rettelse)."""
    if message.raw_mime is not None:
        return  # genforsøg sender præcis det samme indhold med samme Message-ID
    previous = repo.latest_inbound(db, message.ticket_id)
    in_reply_to = previous.internet_message_id if previous else None
    message_id = new_message_id(get_settings().message_id_domain)
    raw = build_mime(
        OutgoingMail(
            from_address=message.from_address,
            to_address=message.to_address,
            subject=message.subject,
            text_body=message.text_body,
            reply_to=message.reply_to,
            in_reply_to=in_reply_to,
            references=in_reply_to,
        ),
        message_id,
    )
    message.internet_message_id = message_id
    message.raw_mime = raw
    message.content_hash = _hash(raw)


def claim_manual_send(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, message_id: uuid.UUID) -> tuple:
    """Trin 1 af manuel afsendelse: lås, kontrollér status, gem forsøget og commit før SMTP."""
    ticket = _own_ticket(db, site_id, ticket_id)
    message = repo.lock_message(db, ticket.id, message_id)
    if message is None:
        raise NotFound("Beskeden findes ikke", code="message_not_found")
    if message.direction != "outbound":
        raise Conflict("Modtagne mails kan ikke sendes", code="message_not_sendable")
    if message.error_code == "stale_booking" or _confirmation_is_stale(db, message):
        if message.status in ("pending", "failed"):
            message.status, message.error_code = "failed", "stale_booking"
            db.commit()
        raise Conflict("Bekræftelsen vedrører en ændret eller aflyst booking", code="stale_booking")
    allowed = ("draft", "failed") if message.kind in MEMBER_KINDS else ("failed",)
    if message.status not in allowed:
        # sending/unknown/sent/pending: ingen blind gensendelse.
        raise Conflict("Beskeden kan ikke sendes i sin nuværende status", code=f"message_{message.status}")
    _prepare_mime(db, message)
    message.status = "sending"
    message.error_code = None
    attempt = SendAttempt(mail_message_id=message.id, content_hash=message.content_hash)
    db.add(attempt)
    db.commit()
    return message.id, attempt.id, message.raw_mime, message.from_address, message.to_address


def _finish_attempt(db: Session, message_id: uuid.UUID, attempt_id: uuid.UUID, outcome: SendOutcome) -> MailMessage:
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
        "mail_send",
        message_id=message_id,
        status=outcome.result,
        error_code=outcome.error_code,
        level=logging.INFO if outcome.result == "sent" else logging.WARNING,
    )
    return message


def send_message(db: Session, site_id: uuid.UUID, ticket_id: uuid.UUID, message_id: uuid.UUID, send: Transport) -> MailMessage:
    """Manuel afsendelse eller genforsøg af kendt fejl. Ændrer aldrig ticket-/bookingstatus."""
    message_id, attempt_id, raw, from_address, to_address = claim_manual_send(db, site_id, ticket_id, message_id)
    try:
        outcome = send(raw, from_address, to_address)
    except Exception:
        outcome = SendOutcome("unknown", "transport_exception")
    return _finish_attempt(db, message_id, attempt_id, outcome)


# --- US2: indlæsning af kundesvar fra medlemmernes indbakker ------------------------------


def _receipt(db: Session, site: MemberSite, mailbox: str, uidvalidity: int, uid: int, content_hash: str,
             result: str, reason: str | None = None, message_id: str | None = None,
             mail_message_id: uuid.UUID | None = None) -> MailboxReceipt:
    receipt = MailboxReceipt(
        member_site_id=site.id, mailbox=mailbox, uidvalidity=uidvalidity, uid=uid,
        internet_message_id=message_id, content_hash=content_hash, result=result,
        reason_code=reason, mail_message_id=mail_message_id,
    )
    db.add(receipt)
    return receipt


def _classify(db: Session, site: MemberSite, mailbox: str, uidvalidity: int, uid: int, raw: bytes | None,
              size: int) -> MailboxReceipt:
    """Afgør, hvad én mail er, og gem kvittering (+ evt. historikpost) i den åbne transaktion."""
    if raw is None:
        return _receipt(db, site, mailbox, uidvalidity, uid, _hash(f"size:{size}".encode()), "unsupported", "too_large")
    content_hash = _hash(raw)
    try:
        parsed = parse_mail(raw)
    except Exception:  # defekt MIME/tegnsæt: behandles ikke som et korrekt svar
        return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "unsupported", "unparseable")
    mid = parsed.message_id

    if mid is None:
        if repo.latest_uidvalidity(db, mailbox) not in (None, uidvalidity):
            # Efter reset kan en mail uden Message-ID ikke skelnes fra en allerede indlæst.
            return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "unmatched", "missing_message_id")
    else:
        if repo.outbound_by_message_ids(db, [mid]):
            return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "own_notification", None, mid)
        previous = repo.previous_receipt_for_message_id(db, mailbox, mid)
        if previous is not None:
            if previous.content_hash == content_hash:
                return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, previous.result, "duplicate",
                                mid, previous.mail_message_id)
            return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "conflict", "message_id_changed", mid)

    if parsed.text_body is None:
        return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "unsupported", "no_text_part", mid)

    candidates = []
    for out in repo.outbound_by_message_ids(db, list(parsed.referenced_ids)):
        ticket = db.get(Ticket, out.ticket_id)
        candidates.append(matching.TicketCandidate(
            ticket_id=ticket.id, member_site_id=ticket.member_site_id, reference=ticket.reference,
            customer_email=ticket_repo.customer_email(db, ticket.id) or "",
        ))
    decision = matching.decide(site.id, parsed.from_address, parsed.subject, candidates)
    if decision.result != "linked":
        return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, decision.result, decision.reason_code, mid)

    message = MailMessage(
        ticket_id=decision.ticket_id,
        kind="customer_reply",
        direction="inbound",
        internet_message_id=mid,
        from_address=parsed.from_address,
        to_address=mailbox,
        subject=parsed.subject,
        text_body=parsed.text_body,
        raw_mime=raw,
        content_hash=content_hash,
        status="received",
        accepted_at=datetime.now(timezone.utc),
    )
    db.add(message)
    db.flush()
    return _receipt(db, site, mailbox, uidvalidity, uid, content_hash, "linked", None, mid, message.id)


def ingest_fetched_mail(db: Session, site: MemberSite, mailbox: str, uidvalidity: int, uid: int,
                        raw: bytes | None, size: int = 0) -> MailboxReceipt | None:
    """Behandl én hentet mail atomisk. Returnerer None, hvis IMAP-identiteten allerede er behandlet."""
    if repo.receipt_exists(db, mailbox, uidvalidity, uid):
        return None
    try:
        receipt = _classify(db, site, mailbox, uidvalidity, uid, raw, size)
        db.commit()
    except IntegrityError:  # en anden proces nåede det først
        db.rollback()
        return None
    log_event(logger, "mail_received", receipt_id=receipt.id, ticket_id=None if receipt.mail_message_id is None
              else db.get(MailMessage, receipt.mail_message_id).ticket_id, status=receipt.result,
              reason_code=receipt.reason_code)
    return receipt


def poll_mailbox(session_factory: Callable[[], Session], reader, site_id: uuid.UUID) -> int:
    """Hent og behandl nye mails fra ét steds indbakke. Fejl isoleres til denne postkasse."""
    with session_factory() as db:
        site = db.get(MemberSite, site_id)
        mailbox = site.mailbox_address
        known = repo.latest_uidvalidity(db, mailbox)
        last = repo.last_uid(db, mailbox, known) if known is not None else 0
    batch = reader.fetch_after(mailbox, known, last)
    count = 0
    with session_factory() as db:
        site = db.get(MemberSite, site_id)
        for fetched in batch.mails:
            if ingest_fetched_mail(db, site, mailbox, batch.uidvalidity, fetched.uid, fetched.raw, fetched.size):
                count += 1
    return count


# --- US3: bookingbekræftelse ----------------------------------------------------------------


def booking_confirmation_text(ticket: Ticket, booking, site: MemberSite, inquiry: Inquiry) -> tuple[str, str]:
    subject = f"[{ticket.reference}] Bookingbekræftelse – {site.name}"
    nights = (booking.departure - booking.arrival).days
    body = "\n".join([
        f"Kære {inquiry.leader_name}",
        "",
        f"Vi bekræfter hermed jeres gruppebooking hos {site.name}.",
        "",
        f"Forespørgselsnummer: {ticket.reference}",
        f"Gruppe: {inquiry.group_name}",
        f"Ankomst: {booking.arrival.isoformat()}",
        f"Afrejse: {booking.departure.isoformat()} ({nights} {'nat' if nights == 1 else 'nætter'})",
        f"Antal personer: {inquiry.people}",
        "",
        "Bookingen er registreret i vores bookingsystem. Svar på denne mail, hvis noget skal ændres.",
        "",
        f"Venlig hilsen\n{site.name}",
    ]) + "\n"
    return subject, body


def create_booking_confirmation(db: Session, ticket: Ticket, booking) -> MailMessage:
    """Én afventende, uforanderlig bekræftelse i samme transaktion som bookingen. Sendes af workeren."""
    site = db.get(MemberSite, ticket.member_site_id)
    inquiry = db.get(Inquiry, ticket.inquiry_id)
    customer = ticket_repo.customer_email(db, ticket.id)
    subject, body = booking_confirmation_text(ticket, booking, site, inquiry)
    previous = repo.latest_inbound(db, ticket.id)
    in_reply_to = previous.internet_message_id if previous else None
    message_id = new_message_id(get_settings().message_id_domain)
    raw = build_mime(OutgoingMail(from_address=site.mailbox_address, to_address=customer, subject=subject,
                                  text_body=body, in_reply_to=in_reply_to, references=in_reply_to), message_id)
    message = MailMessage(
        ticket_id=ticket.id, booking_id=booking.id, booking_arrival=booking.arrival,
        booking_departure=booking.departure, kind="booking_confirmation", direction="outbound",
        internet_message_id=message_id, from_address=site.mailbox_address, to_address=customer,
        subject=subject, text_body=body, raw_mime=raw, content_hash=_hash(raw), status="pending",
    )
    db.add(message)
    return message


def _confirmation_is_stale(db: Session, message: MailMessage) -> bool:
    """Bekræftelsen gælder kun, hvis bookingen stadig er aktiv med de samme datoer."""
    if message.kind != "booking_confirmation":
        return False
    booking = db.get(Booking, message.booking_id)
    return (booking is None or booking.status != "confirmed"
            or (booking.arrival, booking.departure) != (message.booking_arrival, message.booking_departure))


def mark_confirmation_stale_if_unsent(db: Session, booking_id: uuid.UUID) -> None:
    """Ved datoændring/aflysning: en endnu ikke sendt bekræftelse må ikke sendes med forældede oplysninger."""
    message = booking_repo_confirmation(db, booking_id)
    if message is not None and message.status in ("pending", "failed"):
        message.status, message.error_code = "failed", "stale_booking"
