"""SMTP-integration (protokoldetaljer). Ingen forretningsregler her.

Klassificering af afsendelsesresultat (contracts/mail.md):
- "sent":    SMTP-serveren accepterede mailen (betyder ikke læst/leveret til kunden).
- "failed":  kendt fejl, før mailen kan være overdraget (forbindelse, login, afvist modtager/data).
- "unknown": forbindelsen faldt/timeoutede under overdragelsen; mailen KAN være modtaget.
"""

from __future__ import annotations

import smtplib
import socket
from dataclasses import dataclass
from email.message import EmailMessage
from email.policy import SMTP as SMTP_POLICY
from email.utils import format_datetime, make_msgid
from datetime import datetime, timezone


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
