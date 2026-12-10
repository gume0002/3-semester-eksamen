"""Skemaer for login og session."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.api.schemas.common import StrictModel


class LoginIn(StrictModel):
    login: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class ActorOut(StrictModel):
    id: uuid.UUID
    role: Literal["member", "head_office"]
    member_site_id: uuid.UUID | None


class SessionOut(StrictModel):
    actor: ActorOut
    csrf_token: str = Field(max_length=128)
    expires_at: datetime
