"""Fælles FastAPI-dependencies: database, aktør, rolle, origin og CSRF.

Adgang afgøres udelukkende ud fra sessionen i backend. Valg i brugerfladen
(fx en side eller et medlemssted) giver aldrig adgang i sig selv.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.database import get_db
from app.services import auth as auth_service
from app.services.auth import Actor
from app.services.errors import AccessDenied, ValidationFailed

SESSION_COOKIE = "danhostel_session"
CSRF_HEADER = "X-CSRF-Token"

DbSession = Annotated[Session, Depends(get_db)]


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


def get_actor(request: Request, db: DbSession) -> Actor:
    return auth_service.resolve_session(db, request.cookies.get(SESSION_COOKIE))


CurrentActor = Annotated[Actor, Depends(get_actor)]


def require_csrf(request: Request, actor: CurrentActor) -> Actor:
    """Til tilstandsændrende kald med session: samme origin + sessionsbundet CSRF-token."""
    require_allowed_origin(request)
    auth_service.verify_csrf(request.cookies.get(SESSION_COOKIE, ""), request.headers.get(CSRF_HEADER))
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
