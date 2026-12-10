"""Endpoints for login, session og logout."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import (
    SESSION_COOKIE,
    CsrfActor,
    CurrentActor,
    DbSession,
    require_json_from_allowed_origin,
)
from app.api.schemas.auth import ActorOut, LoginIn, SessionOut
from app.api.schemas.common import ErrorOut
from app.config import get_settings
from app.services import auth as auth_service
from app.services.auth import Actor

router = APIRouter(prefix="/api/auth", tags=["auth"])

ERRORS = {401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut}, 429: {"model": ErrorOut}}


def _session_out(actor: Actor, csrf_token: str) -> SessionOut:
    return SessionOut(
        actor=ActorOut(id=actor.account_id, role=actor.role, member_site_id=actor.member_site_id),
        csrf_token=csrf_token,
        expires_at=actor.expires_at,
    )


@router.post(
    "/login",
    response_model=SessionOut,
    responses=ERRORS,
    dependencies=[Depends(require_json_from_allowed_origin)],
    summary="Kontrollér demo-login og opret session",
)
def login(body: LoginIn, response: Response, db: DbSession) -> SessionOut:
    result = auth_service.login(db, body.login, body.password)
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        result.raw_session_id,
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
        path="/",
    )
    return _session_out(result.actor, result.csrf_token)


@router.get("/session", response_model=SessionOut, responses=ERRORS, summary="Aktør og sessionsbundet CSRF-token")
def get_session(request: Request, actor: CurrentActor) -> SessionOut:
    return _session_out(actor, auth_service.csrf_token_for(request.cookies[SESSION_COOKIE]))


@router.post("/logout", status_code=204, responses=ERRORS, summary="Ugyldiggør session og slet cookie")
def logout(actor: CsrfActor, db: DbSession) -> Response:
    auth_service.logout(db, actor)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict", secure=get_settings().cookie_secure)
    return response
