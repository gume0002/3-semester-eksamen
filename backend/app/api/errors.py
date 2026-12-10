"""Fælles fejlformat {code, message, request_id} og request-ID.

Svar indeholder aldrig stack traces, inputværdier, mailtekst eller sessionsværdier.
"""

from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.services.errors import (
    AccessDenied,
    AuthenticationFailed,
    Conflict,
    DomainError,
    NotFound,
    ValidationFailed,
)
from app.services.safe_logging import log_event

logger = logging.getLogger("app.api")

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    ValidationFailed: 422,
    AuthenticationFailed: 401,
    AccessDenied: 403,
    NotFound: 404,
    Conflict: 409,
}


def request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or str(uuid.uuid4())


def error_response(request: Request, status: int, code: str, message: str) -> JSONResponse:
    rid = request_id(request)
    return JSONResponse(
        status_code=status,
        content={"code": code, "message": message, "request_id": rid},
        headers={"X-Request-ID": rid},
    )


def _field_names(exc: RequestValidationError) -> str:
    # Kun feltnavne, aldrig de indtastede værdier (kan være persondata).
    names = sorted({".".join(str(p) for p in err.get("loc", ())[1:]) or "body" for err in exc.errors()})
    return ", ".join(names)[:400]


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_and_unhandled_errors(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        try:
            response = await call_next(request)
        except Exception as exc:
            # Fanges her, så fejlen ikke sendes videre til serveren, der ellers logger hele
            # stack tracen – og fx databasefejl kan indeholde rækkedata (persondata).
            log_event(
                logger,
                "unhandled_error",
                request_id=request.state.request_id,
                error_kind=type(exc).__name__,
                level=logging.ERROR,
            )
            return error_response(request, 500, "internal_error", "Der opstod en uventet fejl")
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        status = next((s for cls, s in STATUS_BY_ERROR.items() if isinstance(exc, cls)), 400)
        return error_response(request, status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 422, "validation_error", f"Ugyldige felter: {_field_names(exc)}")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return error_response(request, exc.status_code, code, str(exc.detail)[:500])
