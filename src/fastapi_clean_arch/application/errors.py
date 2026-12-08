"""Erros da camada de aplicação (autenticação, autorização, conflitos)."""

from __future__ import annotations

from fastapi_clean_arch.domain.errors import ConflictError, DomainError, ForbiddenError


class AuthenticationError(DomainError):
    """Falha de autenticação; a mensagem externa é sempre genérica."""

    code = "authentication_failed"


class InvalidCredentials(AuthenticationError):
    code = "invalid_credentials"


class InvalidToken(AuthenticationError):
    code = "invalid_token"


class EmailAlreadyRegistered(ConflictError):
    code = "email_already_registered"


class AccessDenied(ForbiddenError):
    code = "access_denied"
