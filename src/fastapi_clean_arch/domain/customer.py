"""Cliente da loja_01: e-mail normalizado, papel de acesso e senha hasheada."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from fastapi_clean_arch.domain.errors import InvalidEmail, InvalidValue

_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$")
_NAME_MIN = 2
_NAME_MAX = 120


class Role(StrEnum):
    CUSTOMER = "customer"
    ADMIN = "admin"


@dataclass(frozen=True, slots=True)
class Email:
    """E-mail normalizado (trim + lowercase) e validado por regra simples."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().lower()
        if len(normalized) > 254 or not _EMAIL_RE.fullmatch(normalized):
            raise InvalidEmail("e-mail inválido")
        object.__setattr__(self, "value", normalized)


def _ensure_aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise InvalidValue("datas de domínio precisam de timezone")
    return moment.astimezone(UTC)


@dataclass(slots=True)
class Customer:
    """Agregado raiz de cliente.

    O hash de senha é opaco para o domínio; quem produz e verifica é a porta
    ``PasswordHasher`` da camada de aplicação.
    """

    id: UUID
    name: str
    email: Email
    password_hash: str
    role: Role
    created_at: datetime

    def __post_init__(self) -> None:
        normalized_name = " ".join(self.name.split())
        if not _NAME_MIN <= len(normalized_name) <= _NAME_MAX:
            raise InvalidValue(f"nome deve ter entre {_NAME_MIN} e {_NAME_MAX} caracteres")
        object.__setattr__(self, "name", normalized_name)
        if not self.password_hash:
            raise InvalidValue("hash de senha não pode ser vazio")
        self.created_at = _ensure_aware(self.created_at)

    @classmethod
    def create(
        cls,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: Role = Role.CUSTOMER,
        now: datetime,
        customer_id: UUID | None = None,
    ) -> Customer:
        return cls(
            id=customer_id or uuid4(),
            name=name,
            email=Email(email),
            password_hash=password_hash,
            role=role,
            created_at=now,
        )

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN
