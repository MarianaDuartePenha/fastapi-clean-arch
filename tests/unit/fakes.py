"""Fakes em memória para testar casos de uso sem banco."""

from __future__ import annotations

from datetime import UTC, datetime
from types import TracebackType
from uuid import UUID

from fastapi_clean_arch.application.ports import IssuedToken, TokenClaims
from fastapi_clean_arch.domain.customer import Customer, Email
from fastapi_clean_arch.domain.order import Order

NOW = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, seconds: int) -> None:
        from datetime import timedelta

        self._now += timedelta(seconds=seconds)


class FakeHasher:
    def hash(self, password: str) -> str:
        return f"fake-hash:{password}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == self.hash(password)


class FakeTokenIssuer:
    def __init__(self) -> None:
        self.issued: list[tuple[UUID, frozenset[str]]] = []

    def issue(self, *, subject: UUID, scopes: frozenset[str]) -> IssuedToken:
        self.issued.append((subject, scopes))
        return IssuedToken(value=f"token-for-{subject}", expires_in=900, scopes=scopes)

    def verify(self, token: str) -> TokenClaims:
        subject = UUID(token.removeprefix("token-for-"))
        return TokenClaims(
            subject=subject,
            scopes=frozenset({"orders:read"}),
            jti="fake-jti",
            expires_at=NOW,
        )


class FakeCustomerRepository:
    def __init__(self) -> None:
        self.rows: dict[UUID, Customer] = {}

    def add(self, customer: Customer) -> None:
        self.rows[customer.id] = customer

    def get_by_id(self, customer_id: UUID) -> Customer | None:
        return self.rows.get(customer_id)

    def get_by_email(self, email: Email) -> Customer | None:
        for customer in self.rows.values():
            if customer.email == email:
                return customer
        return None

    def list(self, *, limit: int, offset: int) -> list[Customer]:
        ordered = sorted(self.rows.values(), key=lambda item: item.created_at, reverse=True)
        return ordered[offset : offset + limit]

    def count(self) -> int:
        return len(self.rows)


class FakeOrderRepository:
    def __init__(self) -> None:
        self.rows: dict[UUID, Order] = {}

    def add(self, order: Order) -> None:
        self.rows[order.id] = order

    def get(self, order_id: UUID) -> Order | None:
        return self.rows.get(order_id)

    def save(self, order: Order) -> None:
        if order.id not in self.rows:
            raise LookupError("pedido não encontrado")
        self.rows[order.id] = order

    def list(self, *, customer_id: UUID | None, limit: int, offset: int) -> list[Order]:
        rows = [
            order
            for order in self.rows.values()
            if customer_id is None or order.customer_id == customer_id
        ]
        rows.sort(key=lambda item: item.created_at, reverse=True)
        return rows[offset : offset + limit]

    def count(self, *, customer_id: UUID | None) -> int:
        return len(
            [
                order
                for order in self.rows.values()
                if customer_id is None or order.customer_id == customer_id
            ]
        )


class FakeUnitOfWork:
    def __init__(self, *, fail_on_commit: bool = False) -> None:
        self.customers = FakeCustomerRepository()
        self.orders = FakeOrderRepository()
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.fail_on_commit = fail_on_commit

    def __enter__(self) -> FakeUnitOfWork:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc is not None:
            self.rollbacks += 1
        self.closed = True

    def commit(self) -> None:
        if self.fail_on_commit:
            raise RuntimeError("falha simulada de commit")
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


class FakeUnitOfWorkFactory:
    """Fábrica que devolve a mesma UoW, para inspeção nos testes."""

    def __init__(self, uow: FakeUnitOfWork | None = None) -> None:
        self.uow = uow or FakeUnitOfWork()

    def __call__(self) -> FakeUnitOfWork:
        return self.uow
