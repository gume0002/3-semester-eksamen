"""Forretningsfejl. Services kender ikke HTTP; API-laget oversætter til statuskoder."""

from __future__ import annotations


class DomainError(Exception):
    code = "domain_error"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class ValidationFailed(DomainError):
    """Input overholder ikke en forretningsregel (HTTP 422)."""

    code = "validation_failed"


class AuthenticationFailed(DomainError):
    """Ugyldigt login eller ingen gyldig session (HTTP 401)."""

    code = "unauthenticated"


class AccessDenied(DomainError):
    """Forkert rolle, origin eller CSRF (HTTP 403)."""

    code = "forbidden"


class NotFound(DomainError):
    """Findes ikke eller tilhører et andet medlemssted (HTTP 404)."""

    code = "not_found"


class Conflict(DomainError):
    """Tilstands-/versionskonflikt eller genbrugt nøgle med andet indhold (HTTP 409)."""

    code = "conflict"
