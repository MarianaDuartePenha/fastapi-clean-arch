"""Portas (interfaces) que a aplicação exige do mundo externo.

Infraestrutura implementa estas portas. A aplicação nunca importa SQLAlchemy,
FastAPI, PyJWT ou qualquer detalhe de banco.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol
from uuid import UUID

from fastapi_clean_arch.domain.customer import Customer, Email
from fastapi_clean_arch.domain.order import Order


class CustomerRepository(Protocol):
    def add(self, customer: Customer) -> None: ...

    def get_by_id(self, customer_id: UUID) -> Customer | None: ...

    def get_by_email(self, email: Email) -> Customer | None: ...

    def list(self, *, limit: int, offset: int) -> list[Customer]: ...

    def count(self) -> int: ...


class OrderRepository(Protocol):
    def add(self, order: Order) -> None: ...

    def get(self, order_id: UUID) -> Order | None: ...

    def save(self, order: Order) -> None: ...

    def list(self, *, customer_id: UUID | None, limit: int, offset: int) -> list[Order]: ...

    def count(self, *, customer_id: UUID | None) -> int: ...


class UnitOfWork(Protocol):
    """Fronteira transacional explícita.

    O caso de uso abre o contexto, executa, e chama ``commit``. Qualquer
    exceção dentro do ``with`` provoca ``rollback`` no ``__exit__``.
    """

    @property
    def customers(self) -> CustomerRepository: ...

    @property
    def orders(self) -> OrderRepository: ...

    def __enter__(self) -> UnitOfWork: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


UnitOfWorkFactory = Callable[[], UnitOfWork]


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class IssuedToken:
    value: str
    expires_in: int
    scopes: frozenset[str]


@dataclass(frozen=True, slots=True)
class TokenClaims:
    subject: UUID
    scopes: frozenset[str]
    jti: str
    expires_at: datetime


class TokenIssuer(Protocol):
    def issue(self, *, subject: UUID, scopes: frozenset[str]) -> IssuedToken: ...

    def verify(self, token: str) -> TokenClaims: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    retry_after_seconds: int


class RateLimiter(Protocol):
    def check(self, key: str, *, capacity: int, refill_per_second: float) -> RateLimitDecision: ...


class AppContainer(Protocol):
    """Portas que a camada HTTP enxerga; a implementação concreta fica na composição."""

    @property
    def uow_factory(self) -> UnitOfWorkFactory: ...

    @property
    def hasher(self) -> PasswordHasher: ...

    @property
    def token_issuer(self) -> TokenIssuer: ...

    @property
    def clock(self) -> Clock: ...

    @property
    def rate_limiter(self) -> RateLimiter: ...
