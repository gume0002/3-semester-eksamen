"""Fælles API-skemaer."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    """Ukendte felter afvises (additionalProperties=false i kontrakten)."""

    model_config = ConfigDict(extra="forbid")


class ErrorOut(StrictModel):
    code: str
    message: str
    request_id: uuid.UUID


class ReadyOut(StrictModel):
    ready: bool
