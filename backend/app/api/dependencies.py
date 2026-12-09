"""Fælles FastAPI-dependencies: database, aktør, rolle, origin og CSRF.

Adgang afgøres udelukkende ud fra sessionen i backend. Valg i brugerfladen
(fx en side eller et medlemssted) giver aldrig adgang i sig selv.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyCookie, APIKeyHeader
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.database import get_db
from app.services import auth as auth_service
from app.services.auth import Actor
from app.services.errors import AccessDenied, ValidationFailed

SESSION_COOKIE = "danhostel_session"
CSRF_HEADER = "X-CSRF-Token"

DbSession = Annotated[Session, Depends(get_db)]

# Sikkerhedsskemaer, så OpenAPI/Swagger dokumenterer cookie-session og CSRF-header.
# auto_error=False: fejlene håndteres selv nedenfor med vores fælles fejlformat.
session_cookie_scheme = APIKeyCookie(
    name=SESSION_COOKIE,
    auto_error=False,
    scheme_name="CookieSession",
    description="Sessions-ID sat af POST /api/auth/login (HttpOnly, SameSite=Strict, 8 timer).",
)
csrf_header_scheme = APIKeyHeader(
    name=CSRF_HEADER,
    auto_error=False,
    scheme_name="CSRFToken",
    description="csrf_token fra login/session. Kræves sammen med samme Origin ved tilstandsændrende kald.",
)


def require_allowed_origin(request: Request) -> None:
    origin = (request.headers.get("origin") or "").rstrip("/")
    if origin not in get_settings().allowed_origins:
        raise AccessDenied("Forespørgslen kommer fra en ikke-tilladt oprindelse", code="origin_invalid")


def require_json_from_allowed_origin(request: Request) -> None:
    """Login og formular: korrekt origin og JSON (beskytter mod formular-CSRF fra andre sider)."""
    require_allowed_origin(request)
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "application/json":
        raise ValidationFailed("Forventede application/json", code="content_type_invalid")


def get_actor(db: DbSession, session_id: Annotated[str | None, Security(session_cookie_scheme)]) -> Actor:
    return auth_service.resolve_session(db, session_id)


CurrentActor = Annotated[Actor, Depends(get_actor)]


def require_csrf(
    request: Request,
    actor: CurrentActor,
    csrf_token: Annotated[str | None, Security(csrf_header_scheme)],
) -> Actor:
    """Til tilstandsændrende kald med session: samme origin + sessionsbundet CSRF-token."""
    require_allowed_origin(request)
    auth_service.verify_csrf(request.cookies.get(SESSION_COOKIE, ""), csrf_token)
    return actor


def require_member(actor: CurrentActor) -> Actor:
    if not actor.is_member:
        raise AccessDenied("Kun medlemssteder har adgang", code="role_forbidden")
    return actor


def require_head_office(actor: CurrentActor) -> Actor:
    if not actor.is_head_office:
        raise AccessDenied("Kun hovedkontoret har adgang", code="role_forbidden")
    return actor


MemberActor = Annotated[Actor, Depends(require_member)]
HeadOfficeActor = Annotated[Actor, Depends(require_head_office)]
CsrfActor = Annotated[Actor, Depends(require_csrf)]


# --- Integrationer, som tests kan erstatte via app.dependency_overrides ----------------------


def get_mail_transport():
    """SMTP-afsendelse for medlemmets manuelle afsendelse (samme klassificering som workeren)."""
    from app.integrations.mail import SmtpTransport

    s = get_settings()
    return SmtpTransport(s.smtp_host, s.smtp_port, s.mail_timeout_seconds, s.mailbox_password).send


def get_calendar_source():
    from app.integrations.demo_calendar import DemoCalendarSource

    return DemoCalendarSource()
