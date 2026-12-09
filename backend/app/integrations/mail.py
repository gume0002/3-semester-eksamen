"""SMTP- og IMAP-integration (protokoldetaljer). Ingen forretningsregler her.

Klassificering af afsendelsesresultat (contracts/mail.md):
- "sent":    SMTP-serveren accepterede mailen (betyder ikke læst/leveret til kunden).
- "failed":  kendt fejl, før mailen kan være overdraget (forbindelse, login, afvist modtager/data).
- "unknown": forbindelsen faldt/timeoutede under overdragelsen; mailen KAN være modtaget.
"""

from __future__ import annotations

import imaplib
import re
import smtplib
import socket
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import SMTP as SMTP_POLICY
from email.policy import default as default_policy
from email.utils import format_datetime, getaddresses, make_msgid


@dataclass(frozen=True)
class OutgoingMail:
    from_address: str
    to_address: str
    subject: str
    text_body: str
    reply_to: str | None = None
    in_reply_to: str | None = None
    references: str | None = None


@dataclass(frozen=True)
class SendOutcome:
    result: str  # "sent" | "failed" | "unknown"
    error_code: str | None = None


def new_message_id(domain: str) -> str:
    return make_msgid(domain=domain)


def build_mime(mail: OutgoingMail, message_id: str, sent_at: datetime | None = None) -> bytes:
    msg = EmailMessage()
    msg["From"] = mail.from_address
    msg["To"] = mail.to_address
    if mail.reply_to:
        msg["Reply-To"] = mail.reply_to
    msg["Subject"] = mail.subject
    msg["Date"] = format_datetime(sent_at or datetime.now(timezone.utc))
    msg["Message-ID"] = message_id
    if mail.in_reply_to:
        msg["In-Reply-To"] = mail.in_reply_to
    if mail.references:
        msg["References"] = mail.references
    msg.set_content(mail.text_body)
    return msg.as_bytes(policy=SMTP_POLICY)


class SmtpTransport:
    def __init__(self, host: str, port: int, timeout: float, password: str) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.password = password

    def send(self, raw_mime: bytes, from_address: str, to_address: str) -> SendOutcome:
        # Fase 1: forbind og log ind. Fejl her betyder, at intet er overdraget.
        try:
            client = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
        except (OSError, smtplib.SMTPException):
            return SendOutcome("failed", "smtp_connect_failed")
        try:
            try:
                client.ehlo()
                if self.password and client.has_extn("auth"):
                    client.login(from_address, self.password)
            except smtplib.SMTPAuthenticationError:
                return SendOutcome("failed", "smtp_auth_failed")
            except (OSError, smtplib.SMTPException):
                return SendOutcome("failed", "smtp_handshake_failed")

            # Fase 2: overdragelse. Eksplicit afvisning = failed; afbrydelse = unknown.
            try:
                refused = client.sendmail(from_address, [to_address], raw_mime)
            except smtplib.SMTPRecipientsRefused:
                return SendOutcome("failed", "smtp_recipient_refused")
            except smtplib.SMTPSenderRefused:
                return SendOutcome("failed", "smtp_sender_refused")
            except smtplib.SMTPDataError:
                return SendOutcome("failed", "smtp_data_refused")
            except (socket.timeout, smtplib.SMTPServerDisconnected, OSError):
                return SendOutcome("unknown", "smtp_interrupted")
            if refused:
                return SendOutcome("failed", "smtp_recipient_refused")
            return SendOutcome("sent")
        finally:
            try:
                client.quit()
            except (OSError, smtplib.SMTPException):
                pass


# --- IMAP (US2): hent nye mails fra én postkasse ---------------------------------------

MAX_RAW_BYTES = 1024 * 1024  # 1 MiB i demoen (contracts/mail.md)


@dataclass(frozen=True)
class FetchedMail:
    uid: int
    size: int
    raw: bytes | None  # None, hvis mailen er større end MAX_RAW_BYTES (hentes ikke)


@dataclass(frozen=True)
class MailboxBatch:
    mailbox: str
    uidvalidity: int
    mails: list[FetchedMail]


class ImapError(RuntimeError):
    """Postkassen kunne ikke læses (forbindelse, login eller protokolfejl)."""


def _parse_fetch_items(data: list) -> dict[int, dict]:
    """Uddrag UID, størrelse og evt. indhold fra imaplib's FETCH-svar."""
    items: dict[int, dict] = {}
    for part in data:
        header, body = (part[0], part[1]) if isinstance(part, tuple) else (part, None)
        if not isinstance(header, bytes):
            continue
        text = header.decode("ascii", "replace")
        uid_match = re.search(r"UID (\d+)", text)
        if not uid_match:
            continue
        entry = items.setdefault(int(uid_match.group(1)), {})
        size_match = re.search(r"RFC822\.SIZE (\d+)", text)
        if size_match:
            entry["size"] = int(size_match.group(1))
        if body is not None and "BODY[]" in text:
            entry["raw"] = body
    return items


class ImapReader:
    """Læser INBOX skrivebeskyttet. Flag (læst/ulæst) ændres ikke og bruges ikke."""

    def __init__(self, host: str, port: int, timeout: float, password: str) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.password = password

    def fetch_after(self, mailbox: str, known_uidvalidity: int | None, last_uid: int) -> MailboxBatch:
        try:
            client = imaplib.IMAP4(self.host, self.port, timeout=self.timeout)
        except OSError as exc:
            raise ImapError("imap_connect_failed") from exc
        try:
            client.login(mailbox, self.password)
            typ, _ = client.select("INBOX", readonly=True)
            if typ != "OK":
                raise ImapError("imap_select_failed")
            uidvalidity = int(client.untagged_responses.get("UIDVALIDITY", [b"0"])[0])
            # Ny UIDVALIDITY: postkassen er nulstillet, alt genlæses (dubletter fanges i servicelaget).
            start = last_uid + 1 if uidvalidity == known_uidvalidity else 1
            typ, data = client.uid("SEARCH", None, f"UID {start}:*")
            if typ != "OK":
                raise ImapError("imap_search_failed")
            uids = sorted(u for u in (int(x) for x in (data[0] or b"").split()) if u >= start)
            mails: list[FetchedMail] = []
            for uid in uids:
                typ, sized = client.uid("FETCH", str(uid), "(UID RFC822.SIZE)")
                size = _parse_fetch_items(sized).get(uid, {}).get("size", 0)
                raw = None
                if size <= MAX_RAW_BYTES:
                    typ, full = client.uid("FETCH", str(uid), "(UID BODY.PEEK[])")
                    raw = _parse_fetch_items(full).get(uid, {}).get("raw")
                mails.append(FetchedMail(uid=uid, size=size, raw=raw))
            return MailboxBatch(mailbox=mailbox, uidvalidity=uidvalidity, mails=mails)
        except (imaplib.IMAP4.error, OSError) as exc:
            raise ImapError("imap_protocol_failed") from exc
        finally:
            try:
                client.logout()
            except (imaplib.IMAP4.error, OSError):
                pass


# --- Fortolkning af en indgående mail --------------------------------------------------

MESSAGE_ID_RE = re.compile(r"<[^<>\s]+>")


@dataclass(frozen=True)
class ParsedMail:
    message_id: str | None
    from_address: str | None
    to_addresses: tuple[str, ...]
    subject: str
    text_body: str | None  # None: ingen text/plain-del (HTML-only o.l. understøttes ikke)
    referenced_ids: tuple[str, ...]  # In-Reply-To + References


def parse_mail(raw: bytes) -> ParsedMail:
    msg = BytesParser(policy=default_policy).parsebytes(raw)
    message_ids = MESSAGE_ID_RE.findall(str(msg.get("Message-ID", "")))
    refs: list[str] = []
    for header in ("In-Reply-To", "References"):
        for ref in MESSAGE_ID_RE.findall(str(msg.get(header, ""))):
            if ref not in refs:
                refs.append(ref)
    from_list = getaddresses([str(msg.get("From", ""))])
    to_list = getaddresses([str(v) for v in msg.get_all("To", [])])
    body_part = msg.get_body(preferencelist=("plain",))
    text_body = body_part.get_content() if body_part is not None else None
    return ParsedMail(
        message_id=message_ids[0] if message_ids else None,
        from_address=from_list[0][1] if from_list and from_list[0][1] else None,
        to_addresses=tuple(a for _, a in to_list if a),
        subject=str(msg.get("Subject", "")),
        text_body=text_body,
        referenced_ids=tuple(refs),
    )
