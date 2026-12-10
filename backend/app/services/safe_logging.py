"""Dataminimeret logning.

Kun tekniske felter (ID'er, koder, antal) må logges. Mailtekst, adresser,
passwords og sessionsværdier afvises, så de ikke ved et uheld havner i logs.
"""

from __future__ import annotations

import logging

ALLOWED_SUFFIXES = ("_id", "_code", "_count", "_status", "_kind", "_seconds")
ALLOWED_KEYS = {"event", "request_id", "code", "count", "status", "role", "method", "path"}


def _allowed(key: str) -> bool:
    return key in ALLOWED_KEYS or key.endswith(ALLOWED_SUFFIXES)


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields: object) -> None:
    disallowed = [k for k in fields if not _allowed(k)]
    if disallowed:
        raise ValueError(f"Felter må ikke logges: {', '.join(sorted(disallowed))}")
    parts = " ".join(f"{k}={fields[k]}" for k in sorted(fields))
    logger.log(level, "%s %s", event, parts)
