"""Readiness uden credentials eller interne detaljer."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.dependencies import DbSession
from app.api.errors import error_response
from app.api.schemas.common import ErrorOut, ReadyOut
from app.services import health as health_service

router = APIRouter(prefix="/api/health", tags=["public"])


@router.get("/ready", response_model=ReadyOut, responses={503: {"model": ErrorOut}})
def ready(request: Request, db: DbSession):
    if not health_service.database_ready(db):
        return error_response(request, 503, "not_ready", "Databasen svarer ikke")
    return ReadyOut(ready=True)
