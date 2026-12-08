"""Readiness uden credentials eller interne detaljer."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.api.dependencies import DbSession
from app.api.errors import error_response
from app.api.schemas.common import ErrorOut, ReadyOut

router = APIRouter(prefix="/api/health", tags=["public"])


@router.get("/ready", response_model=ReadyOut, responses={503: {"model": ErrorOut}})
def ready(request: Request, db: DbSession):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return error_response(request, 503, "not_ready", "Databasen svarer ikke")
    return ReadyOut(ready=True)
