"""Política de senha da aplicação (defesa em profundidade além do schema HTTP)."""

from __future__ import annotations

import re

from fastapi_clean_arch.domain.errors import InvalidValue

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
_LETTER = re.compile(r"[A-Za-z]")
_DIGIT = re.compile(r"\d")


def ensure_password_policy(password: str) -> None:
    """Rejeita senhas curtas ou triviais antes de gerar o hash."""
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise InvalidValue(
            f"senha deve ter entre {PASSWORD_MIN_LENGTH} e {PASSWORD_MAX_LENGTH} caracteres"
        )
    if not _LETTER.search(password) or not _DIGIT.search(password):
        raise InvalidValue("senha deve conter ao menos uma letra e um número")
