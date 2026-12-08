"""Konfiguration læses fra miljøvariabler (se .env.example).

Ingen hemmeligheder har standardværdier her: mangler de, fejler opstarten tydeligt.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


class ConfigError(RuntimeError):
    pass


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"Miljøvariablen {name} mangler")
    return value


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    session_secret: str
    allowed_origins: tuple[str, ...]
    cookie_secure: bool
    session_hours: int
    demo_mode: bool
    # Mail (GreenMail i demo/test)
    smtp_host: str
    smtp_port: int
    imap_host: str
    imap_port: int
    mailbox_password: str
    form_sender: str
    message_id_domain: str
    mail_timeout_seconds: float
    mail_poll_seconds: float


@lru_cache
def get_settings() -> Settings:
    secret = _required("SESSION_SECRET")
    if len(secret) < 32:
        raise ConfigError("SESSION_SECRET skal være mindst 32 tegn")
    origins = tuple(
        o.strip().rstrip("/") for o in _required("ALLOWED_ORIGINS").split(",") if o.strip()
    )
    return Settings(
        database_url=os.environ.get("DATABASE_URL", "").strip(),
        session_secret=secret,
        allowed_origins=origins,
        cookie_secure=_flag("COOKIE_SECURE", default=True),
        session_hours=int(os.environ.get("SESSION_HOURS", "8")),
        demo_mode=_flag("DEMO_MODE"),
        smtp_host=os.environ.get("SMTP_HOST", "mail"),
        smtp_port=int(os.environ.get("SMTP_PORT", "3025")),
        imap_host=os.environ.get("IMAP_HOST", "mail"),
        imap_port=int(os.environ.get("IMAP_PORT", "3143")),
        mailbox_password=os.environ.get("MAILBOX_PASSWORD", ""),
        form_sender=os.environ.get("FORM_SENDER", "formular@example.org"),
        message_id_domain=os.environ.get("MESSAGE_ID_DOMAIN", "danhostel-demo.example.org"),
        mail_timeout_seconds=float(os.environ.get("MAIL_TIMEOUT_SECONDS", "5")),
        mail_poll_seconds=float(os.environ.get("MAIL_POLL_SECONDS", "2")),
    )
