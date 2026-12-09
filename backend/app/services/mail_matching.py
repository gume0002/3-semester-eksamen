"""Sikker matchning af et indgående kundesvar til præcis én ticket (contracts/mail.md, FR-011–012).

Ren logik uden database, så reglerne kan testes isoleret. Et svar knyttes kun, når:
  1. modtagerpostkassen tilhører ticketens medlemssted,
  2. afsenderen er forespørgslens kundeadresse (kun domænet normaliseres), og
  3. In-Reply-To/References peger på kendte udgående mails fra netop én ticket.
Emne og afsender alene er aldrig nok. Alt andet efterlades uafklaret med en årsagskode.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

TICKET_REF_RE = re.compile(r"\bDH-\d{6,}\b")


@dataclass(frozen=True)
class TicketCandidate:
    """En ticket, som en af svarets referencer peger på."""

    ticket_id: uuid.UUID
    member_site_id: uuid.UUID
    reference: str
    customer_email: str


@dataclass(frozen=True)
class MatchDecision:
    result: str  # linked | unmatched | conflict
    ticket_id: uuid.UUID | None = None
    reason_code: str | None = None


def normalize_address(address: str | None) -> str | None:
    """Domænet er ikke versalfølsomt; lokalparten bevares (ingen Gmail-lignende aliasregler)."""
    if not address or address.count("@") != 1:
        return None
    local, domain = address.strip().rsplit("@", 1)
    if not local or not domain:
        return None
    return f"{local}@{domain.lower()}"


def decide(
    mailbox_site_id: uuid.UUID,
    from_address: str | None,
    subject: str,
    candidates: list[TicketCandidate],
) -> MatchDecision:
    tickets = {c.ticket_id: c for c in candidates}
    if not tickets:
        return MatchDecision("unmatched", reason_code="no_known_reference")
    if len(tickets) > 1:
        return MatchDecision("conflict", reason_code="ambiguous_reference")

    ticket = next(iter(tickets.values()))
    if ticket.member_site_id != mailbox_site_id:
        return MatchDecision("conflict", reason_code="mailbox_mismatch")

    subject_refs = set(TICKET_REF_RE.findall(subject or ""))
    if subject_refs and subject_refs != {ticket.reference}:
        return MatchDecision("conflict", reason_code="reference_mismatch")

    sender = normalize_address(from_address)
    if sender is None or sender != normalize_address(ticket.customer_email):
        return MatchDecision("unmatched", reason_code="sender_mismatch")

    return MatchDecision("linked", ticket_id=ticket.ticket_id)
