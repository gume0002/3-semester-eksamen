"""FastAPI-applikationen: samler routes, fejlhåndtering og logging.

Lag: api (HTTP/validering) → services (forretningsregler) → data (SQLAlchemy).
Swagger UI: /docs · OpenAPI: /openapi.json
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api import (
    auth,
    errors,
    health,
    hq,
    hq_analytics,
    member_bookings,
    member_calendar,
    member_messages,
    member_tickets,
    public,
)


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(
        title="Danhostel ticket management",
        version="0.1.0",
        description=(
            "Internt ticket management-system til Danhostels gruppeforespørgsler. "
            "Login sætter cookien `danhostel_session` (HttpOnly, SameSite=Strict). "
            "Tilstandsændrende kald kræver samme Origin og headeren `X-CSRF-Token` fra login/session. "
            "Kun fiktive demodata."
        ),
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    errors.install(app)
    app.include_router(public.router)
    app.include_router(auth.router)
    app.include_router(member_tickets.router)
    app.include_router(member_messages.router)
    app.include_router(member_calendar.router)
    app.include_router(member_bookings.router)
    app.include_router(hq.router)
    app.include_router(hq_analytics.router)
    app.include_router(health.router)
    return app


app = create_app()
