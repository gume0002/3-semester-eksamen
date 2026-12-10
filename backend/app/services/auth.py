"""Login, sessioner og CSRF (forretningslaget).

- Passwords hashes med Argon2 (pwdlib).
- Sessions-ID er kryptografisk tilfældigt; kun SHA-256-hash gemmes i databasen.
- CSRF-token = HMAC(serverhemmelighed, sessions-ID). Det kan genberegnes stabilt,
  så flere åbne faner virker, og det er bundet til netop denne session.
- Rolle og medlemssted bestemmes altid ud fra sessionen, aldrig fra klientinput.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.models import AuthSession
from app.data.repositories import accounts as repo
from app.services.errors import AccessDenied, AuthenticationFailed
from app.services.safe_logging import log_event

logger = logging.getLogger(__name__)

_password_hash = PasswordHash.recommended()  # Argon2id
# Bruges når login ikke findes, så svartiden ikke afslører, om kontoen eksisterer.
_DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")


@dataclass(frozen=True)
class Actor:
    """Den autentificerede bruger, som backend har udledt af sessionen."""

    account_id: uuid.UUID
    role: str
    member_site_id: uuid.UUID | None
    session_id_hash: str
    expires_at: datetime

    @property
    def is_member(self) -> bool:
        return self.role == "member"

    @property
    def is_head_office(self) -> bool:
        return self.role == "head_office"


@dataclass(frozen=True)
class LoginResult:
    raw_session_id: str
    csrf_token: str
    actor: Actor


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def normalize_login(login: str) -> str:
    """Ens skrivemåde for login, også med æ/ø/å (Unicode NFC + casefold)."""
    return unicodedata.normalize("NFC", login).strip().casefold()


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token_for(raw_session_id: str) -> str:
    secret = get_settings().session_secret.encode()
    return hmac.new(secret, f"csrf:{raw_session_id}".encode(), hashlib.sha256).hexdigest()


def verify_csrf(raw_session_id: str, provided: str | None) -> None:
    if not provided or not hmac.compare_digest(csrf_token_for(raw_session_id), provided):
        raise AccessDenied("CSRF-token mangler eller er ugyldigt", code="csrf_invalid")


def login(db: Session, login_name: str, password: str, now: datetime | None = None) -> LoginResult:
    now = now or datetime.now(timezone.utc)
    account = repo.get_account_by_login(db, normalize_login(login_name))
    if account is None:
        _password_hash.verify(password, _DUMMY_HASH)
        log_event(logger, "login_failed", code="unknown_account")
        raise AuthenticationFailed("Forkert login eller adgangskode", code="invalid_credentials")
    if not _password_hash.verify(password, account.password_hash) or not account.active:
        log_event(logger, "login_failed", account_id=account.id, code="bad_password_or_inactive")
        raise AuthenticationFailed("Forkert login eller adgangskode", code="invalid_credentials")

    raw_session_id = secrets.token_urlsafe(32)
    csrf_token = csrf_token_for(raw_session_id)
    expires_at = now + timedelta(hours=get_settings().session_hours)
    auth_session = AuthSession(
        id_hash=_sha256(raw_session_id),
        account_id=account.id,
        csrf_token_hash=_sha256(csrf_token),
        created_at=now,
        expires_at=expires_at,
    )
    repo.add_session(db, auth_session)
    db.commit()
    log_event(logger, "login_ok", account_id=account.id, role=account.role)
    actor = Actor(account.id, account.role, account.member_site_id, auth_session.id_hash, expires_at)
    return LoginResult(raw_session_id, csrf_token, actor)


def resolve_session(db: Session, raw_session_id: str | None, now: datetime | None = None) -> Actor:
    """Find aktør ud fra cookie. Fejler ved manglende, udløbet, logget ud eller deaktiveret konto."""
    if not raw_session_id:
        raise AuthenticationFailed("Log ind for at fortsætte")
    now = now or datetime.now(timezone.utc)
    found = repo.get_session_with_account(db, _sha256(raw_session_id))
    if found is None:
        raise AuthenticationFailed("Sessionen er ugyldig")
    auth_session, account = found
    if auth_session.revoked_at is not None or auth_session.expires_at <= now or not account.active:
        raise AuthenticationFailed("Sessionen er udløbet")
    return Actor(account.id, account.role, account.member_site_id, auth_session.id_hash, auth_session.expires_at)


def logout(db: Session, actor: Actor, now: datetime | None = None) -> None:
    repo.revoke_session(db, actor.session_id_hash, now or datetime.now(timezone.utc))
    db.commit()
    log_event(logger, "logout", account_id=actor.account_id)
